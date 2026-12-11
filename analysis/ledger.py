"""Claims ledger: the single source of truth for every number shown anywhere.

Each call to Ledger.claim() records the calling script and line number
automatically, so the provenance drawer can point at the exact code.
"""
import inspect
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"fact", "interpretation", "hypothesis", "recommendation"}


def _clean(v):
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return float(v)
    if hasattr(v, "item"):  # numpy scalar
        return _clean(v.item())
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    return v


class Ledger:
    def __init__(self, meta):
        self.meta = meta
        self.claims = {}

    def claim(self, id, statement, value, *, label, definition, filter, rows,
              source, unit="", ci=None, ci_method=None, display=None,
              caveats=(), hypothesis=None, supports=(), extra=None):
        if id in self.claims:
            raise ValueError(f"duplicate claim id {id}")
        if label not in LABELS:
            raise ValueError(f"bad label {label}")
        frame = inspect.currentframe().f_back
        script = Path(frame.f_code.co_filename).resolve().relative_to(ROOT).as_posix()
        self.claims[id] = _clean({
            "id": id,
            "statement": statement,
            "value": value,
            "unit": unit,
            "display": display if display is not None else (str(value) if not isinstance(value, float) else f"{value:.1f}"),
            "ci": list(ci) if ci is not None else None,
            "ci_method": ci_method,
            "definition": definition,
            "filter": filter,
            "rows": rows,
            "source": source,
            "script": script,
            "line": frame.f_lineno,
            "label": label,
            "hypothesis": hypothesis,
            "supports": list(supports),
            "caveats": list(caveats),
            "extra": extra or {},
        })
        return self.claims[id]

    def write(self, path):
        out = {"meta": _clean(self.meta), "claims": self.claims}
        Path(path).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
