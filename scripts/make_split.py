"""Freeze the dev / held-out split of the gold questions (owner: Avila).

20% of the questions (at least one per category) are held out and never used while
tuning prompts. The split is stratified by category and seeded, so anyone re-running
this script gets the same split.

Usage:  python scripts/make_split.py            # writes eval/gold/split.json
        python scripts/make_split.py --check    # verify the committed split is unchanged

Once split.json is committed it is FROZEN: do not regenerate it after you have looked
at results, even if the gold set grows - add new questions to "dev" by hand instead.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from veriquery.evaluation.gold import SPLIT_FILE, load_gold  # noqa: E402

SEED = 2026
HELDOUT_FRACTION = 0.20


def make_split(questions: list[dict], seed: int = SEED, frac: float = HELDOUT_FRACTION) -> dict:
    by_cat: dict[str, list[str]] = defaultdict(list)
    for q in questions:
        by_cat[q["category"]].append(q["id"])
    target = round(len(questions) * frac)
    rng = random.Random(seed)
    # Proportional share per category, at least one each, then trim/extend to the target.
    shares = {c: max(1, round(len(ids) * frac)) for c, ids in by_cat.items()}
    order = sorted(by_cat, key=lambda c: (-len(by_cat[c]), c))
    i = 0
    while sum(shares.values()) > target and i < 100:
        c = order[i % len(order)]
        if shares[c] > 1:
            shares[c] -= 1
        i += 1
    i = 0
    while sum(shares.values()) < target and i < 100:
        c = order[i % len(order)]
        if shares[c] < len(by_cat[c]):
            shares[c] += 1
        i += 1
    heldout = []
    for c in sorted(by_cat):
        ids = sorted(by_cat[c])
        heldout += rng.sample(ids, shares[c])
    heldout = sorted(heldout)
    dev = sorted(q["id"] for q in questions if q["id"] not in set(heldout))
    return {"seed": seed, "heldout_fraction": frac, "frozen": True,
            "note": "Do not tune prompts on 'heldout'. Run it only with --final.",
            "dev": dev, "heldout": heldout,
            "heldout_by_category": {c: sorted(set(heldout) & set(by_cat[c])) for c in sorted(by_cat)}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    split = make_split(load_gold())
    if a.check:
        current = json.loads(SPLIT_FILE.read_text())
        same = current["heldout"] == split["heldout"]
        print("split.json matches the seeded split" if same else "split.json DIFFERS from the seeded split")
        return 0 if same else 1
    if SPLIT_FILE.exists():
        print(f"{SPLIT_FILE} already exists and is frozen. Not overwriting.")
        return 1
    SPLIT_FILE.write_text(json.dumps(split, indent=2) + "\n")
    print(f"dev {len(split['dev'])} · held-out {len(split['heldout'])}: {', '.join(split['heldout'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
