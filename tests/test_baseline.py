"""LLM-only baseline tests (scripted fake model, no network)."""
import pytest

from fakes import FakeProvider
from veriquery.db.executor import ReadOnlyExecutor
from veriquery.llm.baseline import SQL_SYSTEM, Baseline, extract_sql
from veriquery.llm.provider import LLMError


@pytest.mark.parametrize("reply,expected", [
    ("```sql\nSELECT 1;\n```", "SELECT 1"),
    ("Here you go:\n```SQL\nWITH a AS (SELECT 1) SELECT * FROM a\n```", "WITH a AS (SELECT 1) SELECT * FROM a"),
    ("SELECT Country FROM Customer", "SELECT Country FROM Customer"),
])
def test_extract_sql(reply, expected):
    assert extract_sql(reply) == expected


def test_extract_sql_rejects_prose():
    with pytest.raises(LLMError):
        extract_sql("I cannot answer that.")


def test_baseline_end_to_end(tiny_db):
    p = FakeProvider(["```sql\nSELECT Country, COUNT(*) AS n FROM Customer GROUP BY Country ORDER BY Country\n```",
                      "Germany and Brazil each have one customer."])
    run = Baseline(p, ReadOnlyExecutor(tiny_db)).ask("How many customers per country?")
    assert run.ok, run.error
    assert run.result.columns == ["Country", "n"]
    assert run.answer.startswith("Germany")
    assert run.input_tokens == 200 and len(run.calls) == 2


def test_baseline_reports_bad_sql_instead_of_crashing(tiny_db):
    p = FakeProvider(["```sql\nSELECT nope FROM missing_table\n```"])
    run = Baseline(p, ReadOnlyExecutor(tiny_db)).ask("anything")
    assert not run.ok and "QueryFailed" in run.error and run.answer is None


def test_baseline_cannot_write(tiny_db):
    p = FakeProvider(["DELETE FROM Customer"])
    run = Baseline(p, ReadOnlyExecutor(tiny_db)).ask("delete everyone")
    assert not run.ok
    assert ReadOnlyExecutor(tiny_db).execute("SELECT COUNT(*) FROM Customer").rows == [(3,)]


def test_baseline_prompt_mentions_schema(tiny_db):
    seen = {}

    class Spy(FakeProvider):
        def _call(self, system, user, t, m):
            seen.setdefault("user", user)
            return super()._call(system, user, t, m)

    Baseline(Spy(["```sql\nSELECT 1\n```", "one"]), ReadOnlyExecutor(tiny_db)).ask("q")
    assert "Invoice(" in seen["user"] and "FK Invoice.CustomerId -> Customer.CustomerId" in seen["user"]
    assert "SELECT" in SQL_SYSTEM
