"""Evaluation runner and report tests, on the tiny fixture DB with a scripted fake model."""
import json

from fakes import FakeProvider
from veriquery.db.executor import ReadOnlyExecutor
from veriquery.evaluation import report
from veriquery.evaluation.run import done_keys, run_eval
from veriquery.llm.baseline import Baseline
from veriquery.llm.provider import RateLimited

QS = [
    {"id": "T1", "category": "single_table", "order_matters": False,
     "question": "How many customers?", "gold_sql": "SELECT COUNT(*) FROM Customer"},
    {"id": "T2", "category": "join", "order_matters": True,
     "question": "Invoice totals by country?",
     "gold_sql": "SELECT c.Country, SUM(i.Total) AS t FROM Invoice i JOIN Customer c "
                 "ON c.CustomerId = i.CustomerId GROUP BY c.Country ORDER BY t DESC"},
]


def sql(s):
    return f"```sql\n{s}\n```"


def test_scores_pass_and_fail_and_writes_jsonl(tiny_db, tmp_path):
    replies = [sql("SELECT COUNT(*) AS n FROM Customer"), "Three.",
               sql("SELECT Country FROM Customer"), "Some countries."]   # T2 wrong
    ex = ReadOnlyExecutor(tiny_db)
    out = tmp_path / "r.jsonl"
    res = run_eval(Baseline(FakeProvider(replies), ex), ex, QS, "dev", 1, out, log=lambda *a: None)
    recs = [json.loads(l) for l in out.read_text().splitlines()]
    assert res == {"written": 2, "skipped": 0, "stopped": False}
    assert recs[0]["relaxed"] and recs[0]["strict"]
    assert not recs[1]["relaxed"] and recs[1]["error"] is None


def test_relaxed_pass_with_extra_column(tiny_db, tmp_path):
    replies = [sql("SELECT COUNT(*) FROM Customer"), "a",
               sql("SELECT SUM(i.Total) AS total, c.Country, COUNT(*) AS n FROM Invoice i JOIN Customer c "
                   "ON c.CustomerId = i.CustomerId GROUP BY c.Country ORDER BY total DESC"), "b"]
    ex = ReadOnlyExecutor(tiny_db)
    out = tmp_path / "r.jsonl"
    run_eval(Baseline(FakeProvider(replies), ex), ex, QS, "dev", 1, out, log=lambda *a: None)
    t2 = json.loads(out.read_text().splitlines()[1])
    assert t2["relaxed"] and not t2["strict"]


class StopsAfter(FakeProvider):
    """Answers normally, then behaves like an exhausted free tier."""

    def __init__(self, replies, ok_calls):
        super().__init__(replies)
        self.ok_calls = ok_calls

    def _call(self, system, user, t, m):
        if self.ok_calls == 0:
            raise RateLimited("quota")
        self.ok_calls -= 1
        return super()._call(system, user, t, m)


def test_stops_cleanly_on_quota_and_resumes(tiny_db, tmp_path):
    ex = ReadOnlyExecutor(tiny_db)
    out = tmp_path / "r.jsonl"
    first = StopsAfter([sql("SELECT COUNT(*) FROM Customer"), "a"], ok_calls=2)
    res = run_eval(Baseline(first, ex), ex, QS, "dev", 1, out, log=lambda *a: None)
    assert res["stopped"] and res["written"] == 1
    assert done_keys(out) == {("T1", 1)}          # T2 not recorded as a failure

    second = FakeProvider([sql("SELECT c.Country, SUM(i.Total) FROM Invoice i JOIN Customer c "
                               "ON c.CustomerId = i.CustomerId GROUP BY c.Country ORDER BY 2 DESC"), "b"])
    res = run_eval(Baseline(second, ex), ex, QS, "dev", 1, out, log=lambda *a: None)
    assert res == {"written": 1, "skipped": 1, "stopped": False}
    assert done_keys(out) == {("T1", 1), ("T2", 1)}


def test_report_lists_every_failure(tiny_db, tmp_path):
    ex = ReadOnlyExecutor(tiny_db)
    out = tmp_path / "r.jsonl"
    replies = [sql("SELECT 999"), "x", sql("SELECT nope FROM missing"), ]
    run_eval(Baseline(FakeProvider(replies), ex), ex, QS, "dev", 1, out, log=lambda *a: None)
    recs, _ = report.load(out)
    md = report.render(recs, {"model": "fake", "split": "dev", "questions": 2, "repeats": 1}, "Test")
    assert "All failures (2)" in md and "### T1" in md and "### T2" in md
    assert "QueryFailed" in md
    assert "0.0%" in md


def test_model_latency_excludes_waits(tiny_db):
    class Slow(FakeProvider):
        def _call(self, s, u, t, m):
            self._wait(0.0)  # pacing would be counted here
            return super()._call(s, u, t, m)

    r = Slow(["hi"]).complete("s", "u")
    assert r.wait_ms == 0.0 and r.latency_ms >= 0.0


def test_sql_only_makes_one_call_per_question(tiny_db, tmp_path):
    p = FakeProvider([sql("SELECT COUNT(*) FROM Customer"),
                      sql("SELECT c.Country, SUM(i.Total) FROM Invoice i JOIN Customer c "
                          "ON c.CustomerId = i.CustomerId GROUP BY c.Country ORDER BY 2 DESC")])
    ex = ReadOnlyExecutor(tiny_db)
    out = tmp_path / "r.jsonl"
    run_eval(Baseline(p, ex), ex, QS, "dev", 1, out, log=lambda *a: None, sql_only=True)
    recs = [json.loads(l) for l in out.read_text().splitlines()]
    assert p.calls == 2 and all(r["relaxed"] and r["answer"] is None and r["sql_only"] for r in recs)
