"""Result-set comparison for execution accuracy (owner: Manideep).

Two scores per question, both reported:

* strict  - the predicted rows equal the gold rows, same columns in the same order
            (row order only matters when the gold question says `order_matters`).
* relaxed - every gold column can be matched to a *different* predicted column with
            exactly the same values row by row. Extra predicted columns (an id, a
            count the model added for context) and different column names or column
            order are allowed. This is the score most text-to-SQL papers call
            "execution accuracy".

Numbers are rounded to 2 decimals before comparing, so 35.5 and 35.499999 match.
NULL is kept as NULL: a missing value never equals 0.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from itertools import permutations
from typing import Any, Sequence

Row = Sequence[Any]


def norm(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        f = round(float(v), 2)
        return int(f) if f.is_integer() else f
    return str(v).strip()


def norm_rows(rows: Sequence[Row]) -> list[tuple]:
    return [tuple(norm(v) for v in r) for r in rows]


def _same(a: list[tuple], b: list[tuple], order_matters: bool) -> bool:
    return a == b if order_matters else Counter(a) == Counter(b)


def strict_match(gold: Sequence[Row], pred: Sequence[Row], order_matters: bool) -> bool:
    return _same(norm_rows(gold), norm_rows(pred), order_matters)


def relaxed_match(gold: Sequence[Row], pred: Sequence[Row], order_matters: bool,
                  max_pred_cols: int = 8) -> bool:
    g, p = norm_rows(gold), norm_rows(pred)
    if len(g) != len(p):
        return False
    if not g:
        return True
    gc, pc = len(g[0]), len(p[0])
    if pc < gc or pc > max_pred_cols:
        return _same(g, p, order_matters) if pc == gc else False
    # Columns of the prediction that could stand for each gold column (same value multiset).
    gcol = [Counter(r[i] for r in g) for i in range(gc)]
    pcol = [Counter(r[j] for r in p) for j in range(pc)]
    candidates = [[j for j in range(pc) if pcol[j] == gcol[i]] for i in range(gc)]
    if any(not c for c in candidates):
        return False
    for mapping in permutations(range(pc), gc):
        if all(mapping[i] in candidates[i] for i in range(gc)):
            projected = [tuple(r[j] for j in mapping) for r in p]
            if _same(g, projected, order_matters):
                return True
    return False


def fingerprint(columns: Sequence[str], rows: Sequence[Row], order_matters: bool) -> str:
    """Stable hash of a normalized result, used for expected answers and reruns."""
    r = norm_rows(rows)
    if not order_matters:
        r = sorted(r, key=lambda t: json.dumps(t, default=str))
    payload = json.dumps({"n": len(columns), "rows": r}, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]
