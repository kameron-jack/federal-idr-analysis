"""Independent second computation of the headline numbers.

Shares no code with prepare_data.py or run_analysis.py: it reads the raw CMS zips with the standard-library csv
module (not pandas, not the processed parquet) and the supplemental tables with openpyxl, then compares each
result with outputs/claims.json. Writes outputs/recompute_check.json and exits non-zero on any mismatch.
"""
import csv
import io
import json
import statistics
import sys
import zipfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
C = json.load(open(ROOT / "outputs" / "claims.json", encoding="utf-8"))["claims"]

disputes = {}          # dispute number -> (outcome, default, days)
items = 0
air_items, air_disputes, mixed = 0, set(), set()
ratios, ratios_by = [], {"prov": [], "plan": []}
for q in ("2025-q3", "2025-q4"):
    z = zipfile.ZipFile(RAW / f"federal-idr-puf-{q}.zip")
    for name in z.namelist():
        if not name.endswith(".csv") or "qpa-and-offers" in name:
            continue
        with z.open(name) as fh:
            r = csv.reader(io.TextIOWrapper(fh, encoding="utf-8-sig", newline=""))
            h = next(r)
            i_d, i_o, i_def, i_days, i_prev = (h.index(c) for c in ("Dispute Number", "Payment Determination Outcome", "Default Decision",
                                                                     "Length of Time to Make Determination", "Prevailing Party Offer as % of QPA"))
            air = "air-ambulance" in name.lower() or "air ambulance" in name.lower()
            for row in r:
                items += 1
                first = disputes.setdefault(row[i_d], (row[i_o], row[i_def], int(row[i_days])))
                if first[0] != row[i_o]:
                    mixed.add(row[i_d])
                if air:
                    air_items += 1
                    air_disputes.add(row[i_d])
                try:
                    v = float(row[i_prev])
                except ValueError:
                    continue
                ratios.append(v)
                if row[i_o].startswith("In Favor of Provider"):
                    ratios_by["prov"].append(v)
                elif row[i_o].startswith("In Favor of Plan"):
                    ratios_by["plan"].append(v)

n = len(disputes)
prov = sum(1 for o, _, _ in disputes.values() if o.startswith("In Favor of Provider"))
dflt = [x for x in disputes.values() if x[1] == "Yes"]
cont = [x for x in disputes.values() if x[1] == "No"]
w30 = sum(1 for _, _, days in disputes.values() if days <= 30)


def supp(q, label):
    ws = openpyxl.load_workbook(RAW / f"federal-idr-supplemental-tables-{q}.xlsx", read_only=True, data_only=True)
    for sh in ws.worksheets:
        for row in sh.iter_rows(values_only=True):
            if row and isinstance(row[0], str) and row[0].strip().startswith(label) and len(row) > 3 and row[3] is not None:
                return float(row[3])
    raise KeyError(label)


closed = sum(supp(q, "Total Closed Disputes") for q in ("2025-q3", "2025-q4"))
inel = sum(supp(q, "Found Ineligible") for q in ("2025-q3", "2025-q4"))
cms_prov = sum(supp(q, "Number of Payment Determinations where the Provider") for q in ("2025-q3", "2025-q4"))

checks = {
    "F01": (items, C["F01"]["value"]),
    "F02": (n, C["F02"]["value"]),
    "F03": (round(100 * prov / n, 1), C["F03"]["value"]),
    "D01": (round(100 * len(dflt) / n, 1), C["D01"]["value"]),
    "D02": (round(100 * sum(1 for o, _, _ in cont if o.startswith("In Favor of Provider")) / len(cont), 1), C["D02"]["value"]),
    "T01": (round(100 * w30 / n, 1), C["T01"]["value"]),
    "Q01": (round(statistics.median(ratios) * 100), C["Q01"]["value"]),
    "Q02": (round(statistics.median(ratios_by["prov"]) * 100), C["Q02"]["value"]),
    "E02": (round(100 * inel / closed, 1), C["E02"]["value"]),
    "E03": (round(100 * cms_prov / closed, 1), C["E03"]["value"]),
    "G01 air items": (air_items, C["G01"]["extra"]["tabs"]["Air ambulance"]["line_items"]),
    "G01 air disputes": (len(air_disputes), C["G01"]["extra"]["tabs"]["Air ambulance"]["disputes"]),
    "G02 mixed outcomes": (len(mixed), C["G02"]["value"]),
    "R01": (round(100 * sum(1 for k, x in disputes.items() if k not in air_disputes and x[0].startswith("In Favor of Provider")) / (n - len(air_disputes)), 1), C["R01"]["value"]),
    "F04 CMS total": (sum(supp(q, "Total Payment Determinations Made") for q in ("2025-q3", "2025-q4")), C["F04"]["extra"]["total"]),
}
out = {k: {"independent": a, "ledger": b, "match": abs(a - b) <= (0.05 if isinstance(a, float) else 0)} for k, (a, b) in checks.items()}
(ROOT / "outputs" / "recompute_check.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
for k, v in out.items():
    print(f"{k}: independent {v['independent']}  ledger {v['ledger']}  {'OK' if v['match'] else 'MISMATCH'}")
if not all(v["match"] for v in out.values()):
    sys.exit("recompute mismatch")
