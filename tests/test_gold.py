"""Gold-set integrity: every gold question is well-formed and its SQL runs on Chinook.

The Chinook test is skipped (not failed) when data/chinook.sqlite has not been
downloaded yet, e.g. in CI. Run `make data` locally first.
"""
from pathlib import Path

import pytest
import yaml

from veriquery.db.executor import ReadOnlyExecutor
from veriquery.evaluation.compare import fingerprint

ROOT = Path(__file__).resolve().parents[1]
GOLD = sorted((ROOT / "eval" / "gold").glob("q*.yaml"))
CHINOOK = ROOT / "data" / "chinook.sqlite"
REQUIRED = {"id", "question", "category", "order_matters", "gold_sql", "author", "reviewer"}
CATEGORIES = {"single_table", "join", "aggregation", "time_window", "multi_step"}


def all_questions():
    qs = []
    for f in GOLD:
        qs.extend(yaml.safe_load(f.read_text()) or [])
    return qs


def test_gold_files_exist():
    assert GOLD, "no eval/gold/q*.yaml files found"


def test_gold_well_formed():
    qs = all_questions()
    ids = [q["id"] for q in qs]
    assert len(ids) == len(set(ids)), "duplicate gold ids"
    for q in qs:
        missing = REQUIRED - set(q)
        assert not missing, f"{q.get('id')} missing {missing}"
        assert q["category"] in CATEGORIES, q["id"]
        assert q["gold_sql"].lstrip().upper().startswith(("SELECT", "WITH")), q["id"]


@pytest.mark.skipif(not CHINOOK.exists(), reason="Chinook not downloaded (run `make data`)")
@pytest.mark.parametrize("q", all_questions(), ids=lambda q: q["id"])
def test_gold_sql_runs_on_chinook(q):
    r = ReadOnlyExecutor(CHINOOK).execute(q["gold_sql"])
    assert not r.is_empty, f"{q['id']} returned no rows"


EXPECTED = ROOT / "eval" / "gold" / "expected.json"


@pytest.mark.skipif(not (CHINOOK.exists() and EXPECTED.exists()),
                    reason="needs Chinook and eval/gold/expected.json")
@pytest.mark.parametrize("q", all_questions(), ids=lambda q: q["id"])
def test_gold_result_matches_expected(q):
    import json
    exp = json.loads(EXPECTED.read_text())[q["id"]]
    r = ReadOnlyExecutor(CHINOOK).execute(q["gold_sql"])
    assert fingerprint(r.columns, r.rows, bool(q.get("order_matters"))) == exp["fingerprint"], (
        f"{q['id']}: gold SQL or database changed - rerun scripts/make_expected.py only if intended")
