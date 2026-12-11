"""Build the LinkedIn content pack from the claims ledger.

  content/templates/*.md  ->  content/personal/*.md

Placeholders: {{ID}} is a claim's display value, {{ID.field.sub}} any field of it (list items by index, -1 = last),
{{META.as_of_pretty}} the CMS release date, {{SRC.name}} a source URL from data/raw/sources_manifest.json,
{{D.name}} a phrase derived below from the ledger (still no typed numbers).

Guard: after placeholders and URLs are removed, a template may contain no digits except the definitional
thresholds in ALLOWED (30 business days, 20 employees, the 90-day cooling-off period, the 2025 data year)
and quarter names (Q3, Q4).
Any other digit means a number was typed by hand, and the build fails.
"""
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
L = json.load(open(ROOT / "outputs" / "claims.json", encoding="utf-8"))
C, META = L["claims"], L["meta"]
MAN = json.load(open(ROOT / "data" / "raw" / "sources_manifest.json", encoding="utf-8"))
ASOF = date.fromisoformat(META["as_of"])
ACCESS = date.fromisoformat(C["F01"]["source"]["access_date"])
pretty = lambda d: f"{d:%b} {d.day}, {d.year}"
PH = re.compile(r"\{\{\s*([A-Za-z0-9_]+)(?:\.([A-Za-z0-9_.\-]+))?\s*\}\}")
ALLOWED = {"30", "20", "90", "2025"}


def x1(v):
    return f"{v / 100:.1f}×"


def ctx(cid):
    s = C[cid]["statement"]
    s = s[len("CMS: "):] if s.startswith("CMS: ") else s
    return s[0].upper() + s[1:]


BC = C["Q04"]["extra"]["by_cat"]
LO, HI = BC[0], BC[-1]
D = {
    "q04_lo": f"{x1(LO['median'])} for {LO['cat'].lower()}",
    "q04_hi": f"{x1(HI['median'])} for {HI['cat'].lower()}",
    "q02_plan": f"{C['Q02']['extra']['plan_med'] / 100:g}×",          # 1.05×, as in the ledger statement
    "d02_default": f"{C['D02']['extra']['default_pct']:g}%",
    "ctx_elig": ctx("CTX_ELIG"),
    "ctx_reason": ctx("CTX_REASON"),
    "ctx_bench": ctx("CTX_BENCH"),
    "ctx_rule": C["CTX_RULE"]["statement"],
    "access_pretty": pretty(ACCESS),
    "x01_n": f"{C['X01']['extra']['n']:,}",
}


def src(name):
    hit = [v for k, v in MAN.items() if k == name or k.startswith(name)] if isinstance(MAN, dict) else \
          [v for v in MAN if v.get("file", "").startswith(name)]
    assert len(hit) == 1, (name, len(hit))
    return hit[0]["url"]


def resolve(cid, path):
    if cid == "META":
        return pretty(ASOF) if path == "as_of_pretty" else str(META[path])
    if cid == "D":
        return D[path]
    if cid == "SRC":
        return src(path.replace("_", "-"))
    c = C[cid]
    if not path:
        return str(c["display"])
    v = c
    for part in path.split("."):
        v = v[int(part)] if isinstance(v, list) else v[part]
    if isinstance(v, int) and abs(v) >= 1000:
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def render(text):
    return PH.sub(lambda m: resolve(m.group(1), m.group(2)), text)


def guard(name, text):
    body = text.split("\n---\n", 1)[-1]                       # skip the front matter
    body = PH.sub("", body)
    body = re.sub(r"https?://\S+", "", body)
    body = re.sub(r"\bQ[1-4]\b", "", body)                     # quarter names
    bad = sorted({t for t in re.findall(r"\d[\d,.]*", body) if t.rstrip(".,") not in ALLOWED})
    assert not bad, f"{name}: typed numbers {bad}; put them in the ledger and use a placeholder"


def main():
    out = ROOT / "content" / "personal"
    out.mkdir(parents=True, exist_ok=True)
    for p in sorted((ROOT / "content" / "templates").glob("*.md")):
        t = p.read_text(encoding="utf-8")
        guard(p.name, t)
        note = (f"<!-- GENERATED from content/templates/{p.name} by analysis/build_assets.py. Numbers come from "
                f"outputs/claims.json (CMS data as of {META['as_of']}). Edit the template, not this file. -->\n")
        (out / p.name).write_text(note + render(t), encoding="utf-8")
        print("wrote", (out / p.name).relative_to(ROOT))


if __name__ == "__main__":
    main()
