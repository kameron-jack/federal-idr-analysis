"""Write README.md from outputs/results.json, so every number in the repo's front page comes from the same
generated file as the dashboard, video and article. Run after export_results.py:

    python analysis/build_readme.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = json.load(open(ROOT / "outputs" / "results.json", encoding="utf-8"))
R, META = D["results"], D["meta"]
CFG = json.load(open(ROOT / "content" / "config.json", encoding="utf-8"))
MAN = json.load(open(ROOT / "data" / "raw" / "sources_manifest.json", encoding="utf-8"))


def s(k):
    return R[k]["statement"]


def link(label, key):
    url = CFG.get(key, "")
    return f"[{label}]({url})" if url.startswith("http") else label


lo_hi = R["Q04"]["extra"]["by_cat"]
findings = [
    ("The headline rebuilds", s("F03") + " " + s("F04")),
    ("Eligibility is the first gate", s("E02") + " " + s("E03")),
    ("Defaults don't explain it", s("D01") + " " + s("D02")),
    ("Award size depends on the service", s("Q01") + " " + s("Q04")),
    ("Decisions are getting faster", s("T01") + " " + s("T02")),
    ("The provider share is edging down", s("R03") + " " + s("R04")),
]
checks = ["J01", "J02", "J03", "G02", "R01", "R02", "R04", "F05"]
unknowns = ["U01", "U02", "U03"]

md = f"""# Inside the Federal IDR Dispute System

**{META['title']}**

CMS reports that providers win about {R['CTX_85']['display']} of federal surprise-billing disputes under the No Surprises Act.
This project rebuilds that number from CMS's public claim-level files, checks it against CMS's own tables, and shows
digs into the numbers behind the headline.

{link('**Live dashboard**', 'dashboard_public_url')} · {link('**Article**', 'article_url')} · [Methodology](#methodology) · [Sources](#sources)

![Dashboard](media/cover.png)

## Key findings

Period: {META['period']}. Unit: payment determination (one dispute), unless a finding says line items.

| | Finding |
|---|---|
""" + "\n".join(f"| **{t}** | {x} |" for t, x in findings) + f"""

## Methodology

1. **Fetch.** `analysis/fetch_data.py` downloads the CMS files and records their URLs, sizes and SHA-256 fingerprints in
   `data/raw/sources_manifest.json`. The raw files (about 3 GB) are not in the repo; re-download with
   `python analysis/fetch_data.py --refresh`.
2. **Prepare.** `analysis/prepare_data.py` reads only the columns the analysis needs. Party names are never loaded.
3. **Join.** Each line item is matched to a CMS service type by service code, using CMS's own code ranges
   (Supplemental Table 14). {s('J01')}
4. **Aggregate.** Line items are aggregated to the dispute level. {s('G02')}
5. **Count and check.** `analysis/run_analysis.py` writes every figure to a claims ledger (`outputs/claims.json`);
   `analysis/recompute_independent.py` recomputes the headline figures from the raw files by a separate route, and the
   build fails if they disagree. `analysis/export_results.py` writes `outputs/results.json`, the single file every
   chart, caption and sentence reads from.
6. **Context.** CMS facts quoted for context (volumes, trends, rule dates) are read from CMS's own PDFs by pattern
   match on every build, not typed in.

Each entry in `outputs/results.json` carries its plain-language denominator, a status (**VERIFIED** against a CMS
publication, or **MY CALCULATION**), and the script and line that produced it.

### Robustness checks

""" + "\n".join(f"- {s(k)}" for k in checks) + """

### What the public data can't answer

""" + "\n".join(f"- {s(k)}" for k in unknowns) + f"""

### Limitations

- These are past outcomes, not predictions, and they describe disputes that were filed, not out-of-network care in general.
- Some figures are per line item (offer multiples of the QPA); most are per dispute. Each figure says which.
- Practice size is self-reported in the public file.
- The dashboard lookup hides any cell with fewer than 30 determinations.

## Reproduce

```bash
pip install pandas pyarrow openpyxl pymupdf
python analysis/fetch_data.py        # ~3 GB download, verified against the manifest
python analysis/prepare_data.py
python analysis/run_analysis.py
python analysis/recompute_independent.py
python analysis/export_results.py
python analysis/build_dashboard.py   # writes dashboard/index.html (also published to GitHub Pages)
python analysis/build_readme.py
```

The video, carousel and article graphics are rendered from the same results file (`video/`, Playwright + ffmpeg).

## Repository layout

| Path | What it holds |
|---|---|
| `analysis/` | Data pipeline: fetch, prepare, analyze, independent recompute, export |
| `outputs/` | Generated results: `results.json`, `claims.json`, dashboard data, recompute check |
| `dashboard/` | The interactive dashboard (self-contained HTML) and its template |
| `brand/` | Design tokens shared by the dashboard, video and graphics |
| `video/` | Motion graphics: the shared animation engine and the episode, carousel and cover builds |
| `media/` | Finished assets: video, carousel, cover |
| `data/raw/sources_manifest.json` | Source URLs, access dates and fingerprints |

## Sources

""" + "\n".join(f"- `{name}`: {v['url']} (accessed {v['access_date']})" for name, v in MAN.items()) + f"""

## Disclaimer

Aggregate public data, processed by {CFG['author']}; not CMS data as published. Not affiliated with CMS. Not legal or
billing advice. Views are my own. Code: MIT license.
"""
(ROOT / "README.md").write_text(md, encoding="utf-8")
print("README.md:", len(md.splitlines()), "lines")
