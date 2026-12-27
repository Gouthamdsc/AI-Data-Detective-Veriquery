import pytest

from veriquery.db.executor import (DatabaseUnavailable, QueryFailed, QueryTimeout,
                                   ReadOnlyExecutor)
from veriquery.db.schema import inspect_schema, schema_to_prompt


def test_select_works(tiny_db):
    r = ReadOnlyExecutor(tiny_db).execute("SELECT Country FROM Customer ORDER BY CustomerId")
    assert r.columns == ["Country"]
    assert r.rows == [("Germany",), ("Brazil",), (None,)]


def test_null_is_not_zero(tiny_db):
    r = ReadOnlyExecutor(tiny_db).execute("SELECT Total FROM Invoice WHERE InvoiceId=3")
    assert r.rows == [(None,)]


@pytest.mark.parametrize("sql", [
    "DELETE FROM Customer",
    "DROP TABLE Customer",
    "INSERT INTO Customer VALUES (9,'X')",
    "UPDATE Invoice SET Total=0",
    "CREATE TABLE evil(x)",
])
def test_writes_blocked_at_engine_level(tiny_db, sql):
    ex = ReadOnlyExecutor(tiny_db)
    with pytest.raises(QueryFailed):
        ex.execute(sql)
    assert ex.execute("SELECT COUNT(*) FROM Customer").rows == [(3,)]


def test_row_limit(tiny_db):
    r = ReadOnlyExecutor(tiny_db, max_rows=100).execute("SELECT x FROM Big")
    assert len(r.rows) == 100 and r.truncated


def test_timeout(tiny_db):
    slow = "SELECT COUNT(*) FROM Big a, Big b, Big c"
    with pytest.raises(QueryTimeout):
        ReadOnlyExecutor(tiny_db, timeout_s=0.2).execute(slow)


def test_missing_db(tmp_path):
    with pytest.raises(DatabaseUnavailable):
        ReadOnlyExecutor(tmp_path / "nope.sqlite").execute("SELECT 1")


def test_result_hash_reproducible(tiny_db):
    ex = ReadOnlyExecutor(tiny_db)
    q = "SELECT * FROM Invoice ORDER BY InvoiceId"
    assert ex.execute(q).result_hash == ex.execute(q).result_hash


def test_schema_inspection(tiny_db):
    t = inspect_schema(tiny_db)
    assert set(t) == {"Customer", "Invoice", "Big"}
    fk = t["Invoice"].foreign_keys[0]
    assert (fk.column, fk.ref_table, fk.ref_column) == ("CustomerId", "Customer", "CustomerId")
    assert "FK Invoice.CustomerId -> Customer.CustomerId" in schema_to_prompt(t)
