import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture
def tiny_db(tmp_path) -> Path:
    """A 3-table Chinook-like fixture so tests never need the real download."""
    p = tmp_path / "tiny.sqlite"
    c = sqlite3.connect(p)
    c.executescript("""
        CREATE TABLE Customer(CustomerId INTEGER PRIMARY KEY, Country TEXT);
        CREATE TABLE Invoice(InvoiceId INTEGER PRIMARY KEY,
            CustomerId INTEGER REFERENCES Customer(CustomerId), Total REAL);
        CREATE TABLE Big(x INTEGER);
        INSERT INTO Customer VALUES (1,'Germany'),(2,'Brazil'),(3,NULL);
        INSERT INTO Invoice VALUES (1,1,10.0),(2,1,5.5),(3,2,NULL);
        WITH RECURSIVE s(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM s WHERE i<5000)
        INSERT INTO Big SELECT i FROM s;
    """)
    c.commit()
    c.close()
    return p
