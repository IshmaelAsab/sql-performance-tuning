"""The two embedded engines used to benchmark the SQL patterns offline.

SQLite  - row store with B-tree indexes; stands in for a classic OLTP-style engine (scan vs seek, index design).
DuckDB  - columnar, vectorised, parallel; stands in for an analytical engine.
Neither is SQL Server: absolute timings do not transfer, ratios and plan shapes do.
"""
from __future__ import annotations
import re
import sqlite3
import duckdb
from . import config as C


def sqlite(path=None) -> sqlite3.Connection:
    con = sqlite3.connect(str(path or C.DB_SQLITE))
    con.execute("PRAGMA cache_size = -400000")      # 400 MB page cache: benchmarks run warm
    con.execute("PRAGMA temp_store = MEMORY")
    con.execute("PRAGMA case_sensitive_like = ON")   # lets LIKE 'Q%' use an ordinary index
    return con


def duck(path=None, read_only=True) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path or C.DB_DUCK), read_only=read_only)


def name(con) -> str:
    return "SQLite" if isinstance(con, sqlite3.Connection) else "DuckDB"


def is_sqlite(con) -> bool:
    return isinstance(con, sqlite3.Connection)


def fetch(con, sql):
    return con.execute(sql).fetchall()


def plan(con, sql) -> str:
    """Query plan as text (SQLite: EXPLAIN QUERY PLAN; DuckDB: physical plan operators)."""
    if is_sqlite(con):
        return " | ".join(r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql).fetchall())
    txt = "\n".join(r[1] for r in con.execute("EXPLAIN " + sql).fetchall())
    ops = re.findall(r"[│|]\s+([A-Z][A-Z_ ]{2,})\s+[│|]", txt)
    seen, out = set(), []
    for o in (x.strip() for x in ops):
        if o not in seen:
            seen.add(o); out.append(o)
    return " > ".join(out)


def plan_type(con, sql) -> str:
    """Short classification of the access path, for the plan-type matrix."""
    p = plan(con, sql)
    if not is_sqlite(con):
        return "columnar scan" + (" + hash join" if "HASH_JOIN" in p or "HASH JOIN" in p else "") + (" + window" if "WINDOW" in p else "")
    parts = []
    for step in p.split(" | "):
        if "AUTOMATIC" in step:
            parts.append("automatic index")
        elif "COVERING INDEX" in step:
            parts.append("covering index seek" if step.startswith("SEARCH") else "covering index scan")
        elif "USING INDEX" in step or "USING INTEGER PRIMARY KEY" in step:
            parts.append("index seek" if step.startswith("SEARCH") else "index scan")
        elif (step.startswith("SCAN") and "SUBQUERY" not in step and "CONSTANT ROW" not in step) or (step.startswith("SEARCH") and "USING" not in step):
            parts.append("table scan")
        elif step.startswith("MULTI-INDEX OR"):
            parts.append("multi-index OR")
        if "TEMP B-TREE" in step:
            parts.append("sort")
        if "CORRELATED" in step:
            parts.append("correlated subquery")
    return " + ".join(dict.fromkeys(parts)) or "other"


class Dialect:
    """The few expressions that differ between the engines."""
    def __init__(self, con):
        self.lite = is_sqlite(con)

    def add_days(self, expr, n):
        return f"date({expr}, '{n:+d} day')" if self.lite else f"CAST(CAST({expr} AS DATE) + INTERVAL ({n}) DAY AS DATE)"

    def days_between(self, later, earlier):
        return f"CAST(julianday({later}) - julianday({earlier}) AS INTEGER)" if self.lite else f"date_diff('day', CAST({earlier} AS DATE), CAST({later} AS DATE))"

    def year(self, expr):
        return f"CAST(strftime('%Y', {expr}) AS INTEGER)" if self.lite else f"year({expr})"

    def month(self, expr):
        return f"CAST(strftime('%m', {expr}) AS INTEGER)" if self.lite else f"month({expr})"

    def left1(self, expr):
        return f"substr({expr}, 1, 1)"


def drop_indexes(con, prefix="ix_"):
    for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE ?", (prefix + "%",)).fetchall():
        con.execute(f'DROP INDEX "{n}"')
    con.commit()


def create_index(con, name_, table, cols):
    con.execute(f'CREATE INDEX IF NOT EXISTS "{name_}" ON {table} ({cols})')
    con.execute(f"ANALYZE {table}")
    con.commit()
