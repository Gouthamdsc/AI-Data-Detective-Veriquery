"""Print gold questions with their SQL and results, for second-member review (owner: Goutham).

Usage:  python scripts/review_gold.py G31-G45      # a range
        python scripts/review_gold.py G05 G26      # single ids

For each question, check: does the SQL answer the question as a business user means it?
Right joins? NULLs handled? Ties? Then set `reviewer:` to your name in the YAML file.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from veriquery.db.executor import ReadOnlyExecutor  # noqa: E402
from veriquery.evaluation.gold import load_gold  # noqa: E402


def wanted_ids(args: list[str]) -> set[str]:
    ids = set()
    for a in args:
        m = re.fullmatch(r"G(\d+)-G(\d+)", a.upper())
        if m:
            ids |= {f"G{i:02d}" for i in range(int(m.group(1)), int(m.group(2)) + 1)}
        else:
            ids.add(a.upper())
    return ids


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    ids = wanted_ids(sys.argv[1:])
    ex = ReadOnlyExecutor(ROOT / "data" / "chinook.sqlite")
    for q in load_gold():
        if q["id"] not in ids:
            continue
        r = ex.execute(q["gold_sql"])
        print("=" * 80)
        print(f"{q['id']}  [{q['category']}]  author: {q['author']}  reviewer: {q['reviewer'] or '-'}")
        print(f"Q: {q['question']}")
        if q.get("notes"):
            print(f"Note: {q['notes']}")
        if q.get("formula"):
            print(f"Formula: {q['formula']}")
        print(q["gold_sql"].strip())
        print(f"-> {len(r.rows)} row(s): {' | '.join(r.columns)}")
        for row in r.rows[:8]:
            print("   ", " | ".join("NULL" if v is None else str(v) for v in row))
        if len(r.rows) > 8:
            print(f"    ... {len(r.rows) - 8} more")
    return 0


if __name__ == "__main__":
    sys.exit(main())
