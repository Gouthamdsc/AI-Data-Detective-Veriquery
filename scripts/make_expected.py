"""Record the expected answer of every gold question (owner: Goutham).

Runs each gold SQL on Chinook and stores a fingerprint of its normalized result,
the row count and a short preview in eval/gold/expected.json. The test suite then
checks that nobody changes a gold query or the database without noticing.

Usage:  python scripts/make_expected.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from veriquery.db.executor import ReadOnlyExecutor  # noqa: E402
from veriquery.evaluation.compare import fingerprint, norm_rows  # noqa: E402
from veriquery.evaluation.gold import EXPECTED_FILE, load_gold  # noqa: E402

CHINOOK = ROOT / "data" / "chinook.sqlite"


def main() -> int:
    if not CHINOOK.exists():
        print("data/chinook.sqlite missing - run: python scripts/download_chinook.py")
        return 1
    ex = ReadOnlyExecutor(CHINOOK)
    out = {}
    for q in load_gold():
        r = ex.execute(q["gold_sql"])
        om = bool(q.get("order_matters", False))
        out[q["id"]] = {"columns": r.columns, "row_count": len(r.rows),
                        "fingerprint": fingerprint(r.columns, r.rows, om),
                        "preview": [list(x) for x in norm_rows(r.rows[:3])]}
    EXPECTED_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"Wrote {len(out)} expected answers to {EXPECTED_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
