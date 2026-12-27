"""Read-only SQLite executor (Layer 1 of defense in depth).

Owner: Gowtham. Every query in VeriQuery runs through `ReadOnlyExecutor`.
Guarantees:
  * the database file is opened with SQLite's `mode=ro` URI flag, so writes fail
    at the engine level even if the SQL validator is bypassed;
  * `PRAGMA query_only = ON` as a second engine-level guard;
  * a hard row cap (rows beyond the cap are not fetched; `truncated` is set);
  * a wall-clock timeout enforced with SQLite's progress handler;
  * NULLs are returned as `None` and never coerced to 0.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ExecutorError(Exception):
    """Base class for recoverable execution failures shown to the user."""


class DatabaseUnavailable(ExecutorError):
    pass


class QueryTimeout(ExecutorError):
    pass


class QueryFailed(ExecutorError):
    pass


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple[Any, ...]]
    truncated: bool
    elapsed_ms: float
    sql: str
    db_path: str
    result_hash: str = field(default="")

    @property
    def is_empty(self) -> bool:
        return len(self.rows) == 0

    def to_records(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, r)) for r in self.rows]


def _hash_result(columns: list[str], rows: list[tuple[Any, ...]]) -> str:
    payload = json.dumps({"c": columns, "r": rows}, default=str, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


class ReadOnlyExecutor:
    def __init__(self, db_path: str | Path, max_rows: int = 1000, timeout_s: float = 5.0):
        self.db_path = Path(db_path)
        self.max_rows = max_rows
        self.timeout_s = timeout_s

    def _connect(self) -> sqlite3.Connection:
        if not self.db_path.is_file():
            raise DatabaseUnavailable(f"Database file not found: {self.db_path}")
        uri = f"file:{self.db_path.resolve().as_posix()}?mode=ro"
        try:
            conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
            conn.execute("PRAGMA query_only = ON")
        except sqlite3.Error as e:
            raise DatabaseUnavailable(f"Cannot open database read-only: {e}") from e
        return conn

    def execute(self, sql: str, params: tuple | dict = ()) -> QueryResult:
        conn = self._connect()
        deadline = time.monotonic() + self.timeout_s
        timed_out = {"flag": False}

        def _guard() -> int:
            if time.monotonic() > deadline:
                timed_out["flag"] = True
                return 1  # non-zero aborts the statement
            return 0

        conn.set_progress_handler(_guard, 10_000)
        start = time.perf_counter()
        try:
            cur = conn.execute(sql, params)
            columns = [d[0] for d in (cur.description or [])]
            rows = cur.fetchmany(self.max_rows + 1)
        except sqlite3.OperationalError as e:
            if timed_out["flag"]:
                raise QueryTimeout(f"Query exceeded {self.timeout_s}s limit") from e
            raise QueryFailed(str(e)) from e
        except sqlite3.Error as e:
            raise QueryFailed(str(e)) from e
        finally:
            conn.close()

        truncated = len(rows) > self.max_rows
        rows = [tuple(r) for r in rows[: self.max_rows]]
        elapsed = (time.perf_counter() - start) * 1000
        return QueryResult(columns, rows, truncated, round(elapsed, 2), sql,
                           str(self.db_path), _hash_result(columns, rows))
