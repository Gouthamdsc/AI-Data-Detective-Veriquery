"""Schema inspection: tables, columns, foreign keys (Day 2 starter, owner: Manideep).

Used by schema linking (the LLM prompt) and by the onboarding wizard later.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Column:
    name: str
    type: str
    pk: bool
    notnull: bool


@dataclass
class ForeignKey:
    column: str
    ref_table: str
    ref_column: str


@dataclass
class Table:
    name: str
    columns: list[Column] = field(default_factory=list)
    foreign_keys: list[ForeignKey] = field(default_factory=list)
    row_count: int = 0


def inspect_schema(db_path: str | Path) -> dict[str, Table]:
    uri = f"file:{Path(db_path).resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        names = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        tables: dict[str, Table] = {}
        for n in names:
            q = n.replace('"', '""')
            t = Table(n)
            for _cid, cname, ctype, notnull, _dflt, pk in conn.execute(f'PRAGMA table_info("{q}")'):
                t.columns.append(Column(cname, ctype, bool(pk), bool(notnull)))
            for row in conn.execute(f'PRAGMA foreign_key_list("{q}")'):
                t.foreign_keys.append(ForeignKey(row[3], row[2], row[4]))
            t.row_count = conn.execute(f'SELECT COUNT(*) FROM "{q}"').fetchone()[0]
            tables[n] = t
        return tables
    finally:
        conn.close()


def schema_to_prompt(tables: dict[str, Table]) -> str:
    """Compact text form of the schema for the LLM prompt."""
    lines = []
    for t in tables.values():
        cols = ", ".join(f"{c.name} {c.type}{' PK' if c.pk else ''}" for c in t.columns)
        lines.append(f"{t.name}({cols})  -- {t.row_count} rows")
        for fk in t.foreign_keys:
            lines.append(f"  FK {t.name}.{fk.column} -> {fk.ref_table}.{fk.ref_column}")
    return "\n".join(lines)
