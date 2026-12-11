# Brand guide (placeholder personal brand: Kameron Jackson)

Source of truth: `tokens.json` (mirrored in `tokens.css`). Every asset reads these values: the dashboard (`tokens.css` is inlined at build time), the post graphics and PDFs (`analysis/build_assets.py` reads `tokens.json`). The README header uses the same wordmark convention.

## Palette
| Token | Hex | Use |
|---|---|---|
| navy | `#0B1F3A` | Page header, dark slides, primary text |
| surface / surface-alt | `#FFFFFF` / `#F4F7FA` | Cards / page background |
| accent | `#0F766E` | The one highlighted series, links, and buttons on light backgrounds |
| accent-bright | `#2DD4BF` | Highlights on navy only (fails contrast on white, so never use it there) |
| status-active / resolved / discontinued | `#B45309` / `#15803D` / `#6B7280` | Status only |
| neutral-series | `#9AA8B8` | Every non-highlighted data series |

## Type
Inter → Segoe UI → system UI → Arial. PDFs use Helvetica, the closest built-in equivalent, so no font files are embedded. Weights 400 and 600 only. Scale: 12 / 14 / 16 / 20 / 28 / 40 / 56.

## Components
- **KPI tile:** big number (accent-bright on navy-2), a one-line label, a CI or base count, and a "where this comes from" link. The whole tile is a button that opens the provenance drawer.
- **Card:** white, 1 px border `#D9E1EA`, 10 px radius, card shadow, 24 px padding.
- **Chip:** pill shape with a label-coded color (fact = light blue, interpretation = teal-soft, hypothesis = amber-soft, recommendation = navy).
- **Filter controls:** native `select` and `input` elements with labels above them, in a sticky bar, plus a reset button.
- **Side drawer:** a 560 px panel on the right; `role=dialog`; focus is trapped inside; Esc closes it; focus returns to the element that opened it.
- **Callout:** a 4 px left rule; teal = explainer, amber = caution.
- **Buttons:** outline teal (secondary) and solid teal (primary). One primary button per view.
- **Charts:** takeaway sentence as the title, a description line under it, direct labels, a CI on every estimate, the source in the footer, and a "Where this comes from" link.

## Do / don't
| Do | Don't |
|---|---|
| A takeaway title such as "Injectables are {H1_03} over-represented" (filled in from the ledger) | "Chart 3: Dosage form distribution" |
| Show the CI beside the estimate | Report point estimates alone |
| Highlight one series in teal and gray the rest | Use a rainbow of category colors |
| Use amber only to mean "active / caution" | Use red-alarm styling to create urgency |
| Animate the timeline to show accumulation | Animate on hover just for decoration |
| Write "unknown (not reached)" | Show a median that the data can't support |
| Keep the placeholder label until real brand assets exist | Invent a logo |

## Accessibility checklist
WCAG AA contrast (tested in `tests/test_brand_and_trace.py`), visible focus rings, a skip link, labeled controls, `aria-label` summaries on every SVG chart, alt text for post graphics (`content/personal/graphics/ALT_TEXT.md`), and `prefers-reduced-motion` support. Under reduced motion, count-ups, timeline playback, line draws, and re-rank animations all jump straight to their final state.
