# Inside the Federal IDR Dispute System

**Federal IDR under the No Surprises Act: what's inside the 85%**

CMS reports that providers win about 85% of federal surprise-billing disputes under the No Surprises Act.
This project rebuilds that number from CMS's public claim-level files, checks it against CMS's own tables, and shows
digs into the numbers behind the headline.

[**Live dashboard**](https://kameron-jack.github.io/federal-idr-analysis/) · **Article** · [Methodology](#methodology) · [Sources](#sources)

![Dashboard](media/cover.png)

## Key findings

Period: Payment determinations closed July 1 - December 31, 2025. Unit: payment determination (one dispute), unless a finding says line items.

| | Finding |
|---|---|
| **The headline rebuilds** | Providers, facilities or air ambulance providers prevailed in 85.4% of payment determinations (977,661 of 1,145,029). CMS's own tables report 1,145,039 payment determinations, 85.4% for the provider side. |
| **Eligibility is the first gate** | 19% of disputes closed in the second half of 2025 were found ineligible (271,399 of 1,449,900). Counted against every dispute closed, not only those decided, the provider side won 67% (977,661 of 1,449,900). |
| **Defaults don't explain it** | 17% of determinations were default decisions: one side didn't submit an offer or pay its fees (189,868). The provider side won 90% of default decisions and 84.5% of contested ones. |
| **Award size depends on the service** | The median winning offer was 3.9 times the QPA (394% of it). By service type, the median winning offer ranges from 2.5× the QPA (air ambulance) to 25.0× (neurology procedures). |
| **Decisions are getting faster** | 62% of determinations were made within 30 business days of initiation (707,866). The median time to a determination fell from 28 business days in Q3 to 23 in Q4 2025. |
| **The provider share is edging down** | Over time: 86.8% in 2025 Q3, 83.8% in 2025 Q4. Simpson's-paradox check: the provider share fell from 2025 Q3 to 2025 Q4 overall, and moved the same way in 11 of 11 of the largest service types and states. |

## Methodology

1. **Fetch.** `analysis/fetch_data.py` downloads the CMS files and records their URLs, sizes and SHA-256 fingerprints in
   `data/raw/sources_manifest.json`. The raw files (about 3 GB) are not in the repo; re-download with
   `python analysis/fetch_data.py --refresh`.
2. **Prepare.** `analysis/prepare_data.py` reads only the columns the analysis needs. Party names are never loaded.
3. **Join.** Each line item is matched to a CMS service type by service code, using CMS's own code ranges
   (Supplemental Table 14). Join receipt: 3,007,933 line items in, 3,007,933 out. 91.6% get a CMS service type (2,754,871): 2,722,412 fall in exactly one CPT range, 5,311 in two or more overlapping ranges (the narrowest wins), and 27,148 air ambulance items are typed by their tab. 253,062 (8.4%) match no range: 252,791 are not CPT-style codes and 271 are CPT numbers outside every range.
4. **Aggregate.** Line items are aggregated to the dispute level. Aggregating line items to the dispute level loses nothing: 0 disputes have different outcomes on different line items, and 0 have mixed default flags. 2 line items (2 disputes) have an outcome of N/R; they stay in the denominator and are not counted as provider wins.
5. **Count and check.** `analysis/run_analysis.py` writes every figure to a claims ledger (`outputs/claims.json`);
   `analysis/recompute_independent.py` recomputes the headline figures from the raw files by a separate route, and the
   build fails if they disagree. `analysis/export_results.py` writes `outputs/results.json`, the single file every
   chart, caption and sentence reads from.
6. **Context.** CMS facts quoted for context (volumes, trends, rule dates) are read from CMS's own PDFs by pattern
   match on every build, not typed in.

Each entry in `outputs/results.json` carries its plain-language denominator, a status (**VERIFIED** against a CMS
publication, or **MY CALCULATION**), and the script and line that produced it.

### Robustness checks

- Join receipt: 3,007,933 line items in, 3,007,933 out. 91.6% get a CMS service type (2,754,871): 2,722,412 fall in exactly one CPT range, 5,311 in two or more overlapping ranges (the narrowest wins), and 27,148 air ambulance items are typed by their tab. 253,062 (8.4%) match no range: 252,791 are not CPT-style codes and 271 are CPT numbers outside every range.
- Join sensitivity: if the 5,311 items in overlapping ranges go to the widest range instead of the narrowest, the median winning offer moves by at most 0 percentage points of the QPA in any named service type. None of the overlaps involve a named type; they only move items between small types grouped as 'All other services'.
- Service-type medians match CMS's Table 14 exactly for 11 of 13 types in Q4; the others are anesthesia 359% vs CMS 361%; surgery 1498% vs CMS 1503% of the QPA.
- Aggregating line items to the dispute level loses nothing: 0 disputes have different outcomes on different line items, and 0 have mixed default flags. 2 line items (2 disputes) have an outcome of N/R; they stay in the denominator and are not counted as provider wins.
- Without air ambulance, the provider side won 85.2% of 1,124,394 determinations.
- Across the six largest service types and five largest states, the provider share runs from 81.7% (Anesthesia) to 88.3% (FL). The provider side wins most decisions in every one.
- Simpson's-paradox check: the provider share fell from 2025 Q3 to 2025 Q4 overall, and moved the same way in 11 of 11 of the largest service types and states.
- Rebuilt from the PUF rows, the count is 10 determinations short of CMS's table (1,145,029 vs 1,145,039); the provider share is 85.4% in both.

### What the public data can't answer

- Unknown: whether, when and how much the plan actually paid after a determination. The PUF ends at the decision.
- Unknown: the dollar value of the winning offers for a given determination. Dollar amounts sit in a separate QPA-and-offers tab that has no dispute ID to link it.
- Unknown: why a given dispute was found ineligible, by service type or state. The PUF only holds disputes that reached a determination.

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

- `federal-idr-puf-2025-q3.zip`: https://downloads.cms.gov/files/federal-idr-puf-2025-q3.zip (accessed 2026-12-10)
- `federal-idr-puf-2025-q4.zip`: https://downloads.cms.gov/files/federal-idr-puf-2025-q4.zip (accessed 2026-12-10)
- `federal-idr-supplemental-tables-2025-q3.xlsx`: https://www.cms.gov/priorities/innovation/data-and-reports/2026/federal-idr-supplemental-tables-2025-q3 (accessed 2026-12-10)
- `federal-idr-supplemental-tables-2025-q4.xlsx`: https://www.cms.gov/priorities/innovation/data-and-reports/2026/federal-idr-supplemental-tables-2025-q4 (accessed 2026-12-10)
- `federal-idr-supplemental-background-2025-q3-2025-q4.pdf`: https://www.cms.gov/priorities/innovation/data-and-reports/2026/federal-idr-supplemental-background-2025-q3-2025-q4 (accessed 2026-12-10)
- `federal-idr-puf-data-dictionary.xlsx`: https://www.cms.gov/files/document/federal-idr-puf-data-dictionary.xlsx (accessed 2026-12-10)
- `federal-idr-puf-general-information.pdf`: https://www.cms.gov/files/document/federal-idr-puf-general-information.pdf (accessed 2026-12-10)
- `federal-idr-supplemental-tables-general-information.pdf`: https://www.cms.gov/files/document/federal-idr-supplemental-tables-general-information.pdf (accessed 2026-12-10)
- `federal-idr-puf-data-disclaimer-user-agreement.pdf`: https://www.cms.gov/files/document/federal-idr-puf-data-disclaimer-user-agreement.pdf (accessed 2026-12-10)
- `federal-idr-operations-final-rule-fact-sheet.html`: https://www.cms.gov/newsroom/fact-sheets/federal-independent-dispute-resolution-operations-final-rule (accessed 2026-12-10)
- `federal-idr-operations-implementation-timeline.pdf`: https://www.cms.gov/files/document/federal-idr-operations-implementation-timeline.pdf (accessed 2026-12-10)

## Disclaimer

Aggregate public data, processed by Kameron Jackson; not CMS data as published. Not affiliated with CMS. Not legal or
billing advice. Views are my own. Code: MIT license.
