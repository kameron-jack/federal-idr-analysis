"""Build dashboard/index.html: a single self-contained file with the ledger embedded.

The template holds no numbers. Everything shown comes from outputs/claims.json
(headline values) or outputs/dashboard_data.json (row-level data for filtering).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def safe(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", r"<\/")


def code_map(claims):
    out, cache = {}, {}
    for cid, c in claims.items():
        script = c.get("script")
        if not script:
            continue
        lines = cache.setdefault(script, (ROOT / script).read_text(encoding="utf-8").splitlines())
        ln = c["line"]
        start = max(1, ln - 6)
        end = ln
        while end < len(lines) and end - ln < 14:  # extend to the end of the L.claim(...) call
            end += 1
            if lines[end - 1].rstrip().endswith(")") and lines[end - 1].count("(") <= lines[end - 1].count(")") and not lines[end - 1].startswith(" " * 12):
                break
        out[cid] = {"start": start, "end": end, "lines": lines[start - 1:end]}
    return out


def main():
    ledger = json.load(open(ROOT / "outputs" / "claims.json", encoding="utf-8"))
    data = json.load(open(ROOT / "outputs" / "dashboard_data.json", encoding="utf-8"))
    data["recompute"] = {k: bool(v["match"]) for k, v in json.load(open(ROOT / "outputs" / "recompute_check.json", encoding="utf-8")).items()}  # recompute_independent.py
    cfg = json.load(open(ROOT / "content" / "config.json", encoding="utf-8"))
    tpl = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
    html = (tpl.replace("/*__TOKENS_CSS__*/", (ROOT / "brand" / "tokens.css").read_text(encoding="utf-8"))
               .replace("/*__LEDGER__*/", safe(ledger))
               .replace("/*__DATA__*/", safe(data))
               .replace("/*__CODE__*/", safe(code_map(ledger["claims"])))
               .replace("/*__CONFIG__*/", safe(cfg)))
    assert "/*__" not in html, "unfilled placeholder"
    (ROOT / "dashboard" / "index.html").write_text(html, encoding="utf-8")
    print("wrote dashboard/index.html", len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
