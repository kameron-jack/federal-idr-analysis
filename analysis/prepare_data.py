"""Step 2: stream the CMS Federal IDR PUF CSVs into one compact, de-identified line-item table.

Reads only the columns the analysis needs. Provider and facility names, group names, NPIs, email domains,
health plan names and certified IDR entity names are never read, so they cannot reach any output: this project
reports aggregates only and never names, ranks or profiles a clinician, practice, plan or IDR entity.

Writes data/processed/line_items.parquet (one row per dispute line item, both 2025 Q3 and Q4 files,
OON emergency and non-emergency plus OON air ambulance) and data/processed/prepare_log.json (row counts).
"""
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
QUARTERS = ["2025-q3", "2025-q4"]
KEEP = {  # CMS column -> short name. Identifying columns are deliberately absent.
    "Dispute Number": "dispute", "DLI Number": "dli", "Payment Determination Outcome": "outcome",
    "Default Decision": "default", "Type of Dispute": "dispute_type", "Practice/Facility Size": "size",
    "Health Plan Type": "plan_type", "Length of Time to Make Determination": "days",
    "Dispute Line Item Type": "dli_type", "Type of Service Code": "code_type", "Service Code": "code",
    "Location of Service": "state", "Provider/Facility Offer as % of QPA": "prov_pct",
    "Health Plan/Issuer Offer as % of QPA": "plan_pct", "Offer Selected from Provider or Issuer": "selected",
    "Prevailing Party Offer as % of QPA": "prev_pct", "Initiating Party": "initiator", "Date of Initiation": "init_date",
}
NEVER = {"Provider/Facility Group Name", "Provider/Facility Name", "Provider Email Domain", "Provider/Facility NPI Number",
         "Health Plan/Issuer Name", "Health Plan/Issuer Email Domain", "Certified IDR Entity"}
NUM = ["days", "prov_pct", "plan_pct", "prev_pct"]


def member(z, kind):
    names = [n for n in z.namelist() if n.endswith(".csv") and kind in n]
    assert len(names) == 1, (kind, z.namelist())
    return names[0]


def read(zpath, kind, quarter, log):
    z = zipfile.ZipFile(zpath)
    name = member(z, kind)
    with z.open(name) as fh:
        header = pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8-sig"), nrows=0).columns.tolist()
    cols = [c for c in header if c in KEEP]
    assert not set(cols) & NEVER
    parts, n = [], 0
    with z.open(name) as fh:
        for ch in pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8-sig"), usecols=cols, dtype=str, chunksize=500_000, keep_default_na=False):
            n += len(ch)
            parts.append(ch.rename(columns=KEEP))
    df = pd.concat(parts, ignore_index=True)
    if "size" not in df:
        df["size"] = "Not reported (air ambulance)"
    df["quarter"] = quarter.upper().replace("-", " ")
    df["file"] = "Air ambulance" if "air" in kind else "Emergency and non-emergency"
    log[f"{quarter} {kind}"] = {"member": name, "rows": n, "columns_read": cols}
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log, frames = {}, []
    for q in QUARTERS:
        zp = RAW / f"federal-idr-puf-{q}.zip"
        frames.append(read(zp, "oon-emergency", q, log))
        frames.append(read(zp, "oon-air-ambulance", q, log))
    df = pd.concat(frames, ignore_index=True)
    raw_text = {c: df[c].copy() for c in NUM}
    for c in NUM:  # CMS codes: N/R not reported, N/A not applicable, + QPA not reported, ^ suppressed, * median zero
        df[c] = pd.to_numeric(df[c].str.replace(",", ""), errors="coerce")
    log["non_numeric_codes"] = {c: raw_text[c][df[c].isna()].value_counts().head(8).to_dict() for c in NUM}
    for c in ["outcome", "default", "dispute_type", "size", "plan_type", "dli_type", "code_type", "state", "selected", "initiator", "file", "quarter"]:
        df[c] = df[c].astype("category")
    df["init_date"] = pd.to_datetime(df["init_date"], errors="coerce")
    df.to_parquet(OUT / "line_items.parquet", index=False)
    log["total_rows"] = len(df)
    (OUT / "prepare_log.json").write_text(json.dumps(log, indent=2, default=str), encoding="utf-8")
    print("line items:", len(df), "disputes:", df["dispute"].nunique())


if __name__ == "__main__":
    main()
