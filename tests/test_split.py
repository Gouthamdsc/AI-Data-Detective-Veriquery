"""The held-out split is frozen, stratified and disjoint from dev."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from make_split import make_split  # noqa: E402
from veriquery.evaluation.gold import SPLIT_FILE, load_gold  # noqa: E402


@pytest.fixture
def split():
    if not SPLIT_FILE.exists():
        pytest.skip("eval/gold/split.json not created yet (python scripts/make_split.py)")
    return json.loads(SPLIT_FILE.read_text())


def test_split_covers_every_question_once(split):
    ids = {q["id"] for q in load_gold()}
    dev, held = set(split["dev"]), set(split["heldout"])
    assert not dev & held
    assert dev | held == ids


def test_heldout_is_about_20_percent_and_every_category(split):
    qs = load_gold()
    assert len(split["heldout"]) == round(0.2 * len(qs))
    cats = {q["category"] for q in qs}
    held_cats = {q["category"] for q in qs if q["id"] in set(split["heldout"])}
    assert held_cats == cats


def test_committed_split_was_not_regenerated(split):
    assert make_split(load_gold())["heldout"] == split["heldout"]


def test_split_is_deterministic():
    qs = load_gold()
    assert make_split(qs) == make_split(qs)
