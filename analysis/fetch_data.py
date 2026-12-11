"""Step 1: download the public CMS Federal IDR files and fingerprint them.

  python analysis/fetch_data.py            fingerprint the files already in data/raw (no network)
  python analysis/fetch_data.py --refresh  re-download every file from CMS first (numbers may change)

Writes data/raw/sources_manifest.json: URL, access date, bytes and SHA-256 for each file.
Source page (checked 2026-12-10): https://www.cms.gov/nosurprises/policies-and-resources/reports
(redirects to /initiatives/no-surprise-billing/overview/policies-resources/independent-dispute-resolution-reports).
Terms: CMS Data Disclaimer - User Agreement (federal-idr-puf-data-disclaimer-user-agreement.pdf): public download,
cite CMS as the source, do not present altered data as CMS data.
"""
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CMS = "https://www.cms.gov"
FILES = {
    "federal-idr-puf-2025-q3.zip": "https://downloads.cms.gov/files/federal-idr-puf-2025-q3.zip",
    "federal-idr-puf-2025-q4.zip": "https://downloads.cms.gov/files/federal-idr-puf-2025-q4.zip",
    "federal-idr-supplemental-tables-2025-q3.xlsx": CMS + "/priorities/innovation/data-and-reports/2026/federal-idr-supplemental-tables-2025-q3",
    "federal-idr-supplemental-tables-2025-q4.xlsx": CMS + "/priorities/innovation/data-and-reports/2026/federal-idr-supplemental-tables-2025-q4",
    "federal-idr-supplemental-background-2025-q3-2025-q4.pdf": CMS + "/priorities/innovation/data-and-reports/2026/federal-idr-supplemental-background-2025-q3-2025-q4",
    "federal-idr-puf-data-dictionary.xlsx": CMS + "/files/document/federal-idr-puf-data-dictionary.xlsx",
    "federal-idr-puf-general-information.pdf": CMS + "/files/document/federal-idr-puf-general-information.pdf",
    "federal-idr-supplemental-tables-general-information.pdf": CMS + "/files/document/federal-idr-supplemental-tables-general-information.pdf",
    "federal-idr-puf-data-disclaimer-user-agreement.pdf": CMS + "/files/document/federal-idr-puf-data-disclaimer-user-agreement.pdf",
    # context for "why now" (cited, not analyzed): the 2026 Federal IDR Operations final rules
    "federal-idr-operations-final-rule-fact-sheet.html": CMS + "/newsroom/fact-sheets/federal-independent-dispute-resolution-operations-final-rule",
    "federal-idr-operations-implementation-timeline.pdf": CMS + "/files/document/federal-idr-operations-implementation-timeline.pdf",
}
ACCESS_DATE = "2026-12-10"   # date the files in data/raw were downloaded


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    access = ACCESS_DATE
    if "--refresh" in sys.argv:
        access = date.today().isoformat()
        for name, url in FILES.items():
            print("downloading", name)
            subprocess.run(["curl", "-sSL", "-A", "Mozilla/5.0", "-o", str(RAW / name), url], check=True)
    man = {}
    for name, url in FILES.items():
        p = RAW / name
        if not p.exists():
            raise SystemExit(f"missing {p}; run with --refresh")
        man[name] = {"url": url, "access_date": access, "bytes": p.stat().st_size, "sha256": sha256(p)}
        print(f"{name}: {man[name]['bytes']:,} bytes  {man[name]['sha256'][:16]}")
    (RAW / "sources_manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
