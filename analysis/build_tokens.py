"""Generate brand/tokens.css from brand/tokens.json (the single source of truth for every surface)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def lum(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


PAIRS = [("navy", "surface"), ("accent", "surface"), ("accent", "surface-alt"), ("ink-muted", "surface"), ("ink-muted", "surface-alt"),
         ("accent-bright", "navy"), ("on-navy-muted", "navy"), ("sky-700", "surface-alt"), ("status-active", "surface"),
         ("status-resolved", "surface"), ("status-discontinued", "surface"), ("violet-800", "violet-100"), ("amber-800", "amber-100"),
         ("accent", "accent-soft"), ("sky-700", "sky-100"), ("on-navy", "sky-700"), ("on-navy", "accent")]


def main():
    p = ROOT / "brand" / "tokens.json"
    t = json.load(open(p, encoding="utf-8"))
    t["contrast_checked_pairs"] = {f"{fg} on {bg}": contrast(t["color"][fg], t["color"][bg]) for fg, bg in PAIRS}
    json.dump(t, open(p, "w", encoding="utf-8"), indent=2)
    m, f = t["motion"], t["font"]
    out = ["/* GENERATED from brand/tokens.json by analysis/build_tokens.py. Edit the JSON, not this file.",
           "   One brand and motion system shared by the story, dashboard, video and PDFs. */", ":root {"]
    out += [f"  --c-{k}: {v};" for k, v in t["color"].items()]
    out += [f"  --grad: {t['gradient']['brand']};", f"  --grad-btn: {t['gradient']['button']};", "",
            f"  --font: {f['family']};", f"  --mono: ui-monospace, 'Cascadia Code', 'SF Mono', Consolas, monospace;",
            f"  --fw-regular: {f['weight-regular']};", f"  --fw-strong: {f['weight-strong']};",
            "  " + " ".join(f"--fs-{k}: {v}px;" for k, v in f["size"].items()),
            f"  --lh-tight: {f['line-height']['tight']}; --lh-body: {f['line-height']['body']};", "",
            "  " + " ".join(f"--sp-{k}: {v}px;" for k, v in t["space"].items()),
            "  " + " ".join(f"--r-{k}: {v}px;" for k, v in t["radius"].items()),
            f"  --shadow-card: {t['shadow']['card']};", f"  --shadow-lift: {t['shadow']['lift']};", f"  --shadow-drawer: {t['shadow']['drawer']};", "",
            f"  --ease: {m['ease-standard']}; --ease-emph: {m['ease-emphasized']}; --ease-exit: {m['ease-exit']};",
            f"  --dur-fast: {m['duration-fast-ms']}ms; --dur-base: {m['duration-base-ms']}ms; --dur-slow: {m['duration-slow-ms']}ms; --dur-build: {m['duration-build-ms']}ms;",
            f"  --lift: -{m['hover-lift-px']}px; --press: {m['press-scale']};", "}",
            "@media (prefers-reduced-motion: reduce) {",
            "  :root { --dur-fast: 0ms; --dur-base: 0ms; --dur-slow: 0ms; --dur-build: 0ms; --lift: 0px; --press: 1; }",
            "  *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; }", "}", ""]
    (ROOT / "brand" / "tokens.css").write_text("\n".join(out), encoding="utf-8")
    bad = {k: v for k, v in t["contrast_checked_pairs"].items() if v < 4.5}
    print("wrote brand/tokens.css", "contrast failures:" if bad else "all pairs AA", bad or "")


if __name__ == "__main__":
    main()
