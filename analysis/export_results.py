"""Export outputs/results.json: the video's single source of truth (spec v2, build requirement 1).

Every claim in outputs/claims.json, flattened to: number, display, denominator in words, source, the code that produced it
(script and line), and a status: VERIFIED (published by CMS or the Federal Register and checked in the document) or
MY CALCULATION (computed by this project's code from CMS's public files).

VIDEO lists the claims the video may show or say. Each must have a plain-words denominator below; the build fails otherwise.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
L = json.load(open(ROOT / "outputs" / "claims.json", encoding="utf-8"))
C, META = L["claims"], L["meta"]

# Plain-words denominator for every number the video uses (spec E: denominator discipline).
DENOM = {
    "CTX_85": "of payment determinations, Jul–Dec 2025 (CMS's wording)",
    "F04": "of payment determinations in CMS's own tables",
    "F01": "line items (one billed item or service each) in disputes that reached a decision",
    "F02": "disputes, each with one payment determination",
    "F03": "of payment determinations (disputes decided)",
    "F05": "determinations: CMS's table count minus the public file's count",
    "G01": "line items, by tab of the public file",
    "G02": "disputes whose line items disagree on the outcome",
    "J01": "of line items",
    "E02": "of all closed disputes, any reason",
    "E03": "of all closed disputes, any reason",
    "D02": "of contested decisions (no default)",
    "Q04": "winning offer ÷ QPA, median per service type, line items with a reported ratio",
    "X02": "of past decisions for this service type and state",
    "CTX_FEE": "per party per dispute",
    "CTX_GAP": "n/a (explains the gap)",
    "CTX_PORTAL": "n/a (a date)",
    "CTX_VOL": "disputes initiated per half-year (CMS)",
    "CTX_ELIG": "of closed disputes found ineligible, per half-year (CMS)",
    "CTX_30D": "of payment determinations made within 30 business days (CMS)",
    "CTX_PD": "payment determinations per half-year (CMS)",
    "CTX_CONC": "of disputes initiated, Jul–Dec 2025 (CMS)",
    "E01": "of initiated disputes",
}
VIDEO = ["CTX_85", "F04", "F01", "F02", "F03", "F05", "G01", "G02", "J01", "E02", "E03", "D02", "Q04", "X02", "CTX_FEE", "CTX_GAP", "CTX_PORTAL", "CTX_VOL", "CTX_ELIG", "CTX_30D", "CTX_PD", "CTX_CONC", "E01"]
VERIFIED = {"F04", "D03"}   # CMS's own published counts (Tables 12); CTX_* are CMS or Federal Register statements


def status(cid):
    return "VERIFIED" if cid.startswith("CTX_") or cid in VERIFIED else "MY CALCULATION"


def main():
    missing = [c for c in VIDEO if c not in DENOM or c not in C]
    assert not missing, f"video claims without a denominator or missing from the ledger: {missing}"
    lin = json.load(open(ROOT / "outputs" / "dashboard_data.json", encoding="utf-8"))["lineage"]
    out = {"meta": META, "video": VIDEO, "results": {},
           "lineage": {"dispute": lin["dispute"], "lines": lin["joined"], "states": [r["state"] for r in lin["puf"]["sample"]],
                       "ranges": lin["t14"]["sample"], "source_puf": lin["puf"]["file"], "source_t14": lin["t14"]["file"]}}
    for cid, c in C.items():
        out["results"][cid] = {
            "statement": c["statement"], "value": c["value"], "display": c["display"], "unit": c["unit"], "label": c["label"],
            "denominator": DENOM.get(cid, c["definition"]), "n": c["rows"], "ci": c["ci"], "ci_method": c["ci_method"],
            "status": status(cid), "source": c["source"], "code": f"{c['script']}:{c['line']}", "caveats": c["caveats"], "extra": c["extra"],
        }
    (ROOT / "outputs" / "results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"results.json: {len(out['results'])} results, {len(VIDEO)} used by the video")


if __name__ == "__main__":
    main()
