"""Ingest the offline extracts, write the parquet layers and load the two embedded databases.

Extract conventions (bcp): an empty field is NULL; a single NUL character is an empty string.
Nothing here connects to the source database.
"""
from __future__ import annotations
import hashlib
import json
import sqlite3
import duckdb
import pandas as pd
from . import config as C

V, I, D, M, F = "VARCHAR", "BIGINT", "DATE", "DECIMAL(19,4)", "DOUBLE"
SCHEMA = {
    "Calendar": dict(Date=D, ISO=V, datenum=I, DOW=V, DOWint=I, Year=I, Month=I, DOM=I, MonthAbbr=V, DOY=I, Mondays=I, Tuesdays=I,
                     Wednesdays=I, Thursdays=I, Fridays=I, Saturdays=I, Sundays=I, NumHolidays=I, HolidayName=V, HolidayType=V,
                     hol_National=V, hol_Minor=V, hol_Christian=V, hol_Jewish=V, hol_Muslim=V, hol_Chinese=V, hol_Other=V),
    "Campaigns": dict(CampaignId=I, CampaignName=V, Channel=V, Discount=I, FreeShppingFlag=V),
    "Customers": dict(CustomerId=I, HouseholdId=I, Gender=V, FirstName=V),
    "OrderLines": dict(OrderLineId=I, OrderId=I, ProductId=I, ShipDate=D, BillDate=D, UnitPrice=M, NumUnits=I, TotalPrice=M),
    "Orders": dict(OrderId=I, CustomerId=I, CampaignId=I, OrderDate=D, City=V, State=V, ZipCode=V, PaymentType=V, TotalPrice=M,
                   NumOrderLines=I, NumUnits=I),
    "Products": dict(ProductId=I, Name=V, GroupCode=V, GroupName=V, IsInStock=V, FullPrice=M),
    "Subscribers": dict(SubscriberId=I, RatePlan=V, MonthlyFee=F, Market=V, Channel=V, StartDate=D, StopDate=D, StopType=V, Tenure=I, IsActive=I),
    "ZipCensus": dict(state=V, zcta5=V, ZIPName=V, County=V, Stab=V, Latitude=F, Longitude=F, LandSQMI=F, TotPop=I, TotHHs=I,
                      MedianAge=F, MedianHHInc=M, MedianFamInc=M),
}
SQLITE_TYPE = {V: "TEXT", I: "INTEGER", D: "TEXT", M: "REAL", F: "REAL"}


def _select(table):
    cols = []
    for c, t in SCHEMA[table].items():
        if t == V:
            cols.append(f"replace(\"{c}\", chr(0), '') AS \"{c}\"")          # NUL character = empty string
        else:
            cols.append(f'CAST("{c}" AS {t}) AS "{c}"')
    src = (C.RAW / f"{table}.tsv").as_posix()
    return f"SELECT {', '.join(cols)} FROM read_csv('{src}', delim='\t', header=true, quote='', escape='', all_varchar=true, nullstr='')"


def build_parquet(tables=None):
    """raw TSV -> typed parquet (one file per table). Returns row counts."""
    con = duckdb.connect()
    out = {}
    for t in tables or SCHEMA:
        path = (C.DATA / f"{t}.parquet").as_posix()
        con.execute(f"COPY ({_select(t)}) TO '{path}' (FORMAT parquet, COMPRESSION zstd)")
        out[t] = con.execute(f"SELECT count(*) FROM '{path}'").fetchone()[0]
    con.close()
    return out


def parquet(name) -> str:
    return (C.DATA / f"{name}.parquet").as_posix()


def table(name) -> pd.DataFrame:
    return pd.read_parquet(C.DATA / f"{name}.parquet")


def build_duckdb(extra=()):
    if C.DB_DUCK.exists():
        C.DB_DUCK.unlink()
    con = duckdb.connect(str(C.DB_DUCK))
    for t in list(SCHEMA) + list(extra):
        con.execute(f'CREATE TABLE "{t}" AS SELECT * FROM \'{parquet(t)}\'')
    con.execute("CHECKPOINT"); con.close()


def build_sqlite(extra=()):
    """Plain heap tables with no keys and no indexes, so that every index in the notebooks is a deliberate choice."""
    if C.DB_SQLITE.exists():
        C.DB_SQLITE.unlink()
    lite = sqlite3.connect(str(C.DB_SQLITE))
    lite.execute("PRAGMA journal_mode = OFF"); lite.execute("PRAGMA synchronous = OFF")
    d = duckdb.connect()
    for t in list(SCHEMA) + list(extra):
        info = d.execute(f"DESCRIBE SELECT * FROM '{parquet(t)}'").fetchall()
        names = [r[0] for r in info]
        def styp(x):
            return "INTEGER" if "INT" in x else ("REAL" if x.startswith(("DECIMAL", "DOUBLE", "FLOAT")) else "TEXT")
        lite.execute(f'CREATE TABLE "{t}" (' + ", ".join(f'"{n}" {styp(ty)}' for n, ty in [(r[0], r[1]) for r in info]) + ")")
        sel = ", ".join(f'CAST("{r[0]}" AS VARCHAR) AS "{r[0]}"' if r[1] == "DATE" else (f'CAST("{r[0]}" AS DOUBLE) AS "{r[0]}"' if r[1].startswith("DECIMAL") else f'"{r[0]}"') for r in info)
        cur = d.execute(f"SELECT {sel} FROM '{parquet(t)}'")
        ins = f'INSERT INTO "{t}" VALUES (' + ",".join("?" * len(names)) + ")"
        while True:
            chunk = cur.fetchmany(200_000)
            if not chunk:
                break
            lite.executemany(ins, chunk)
        lite.commit()
    lite.close(); d.close()


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest().upper()


def manifest(folder, pattern, out_name="_manifest.csv", rows=None):
    """Write a manifest (file, bytes, sha256, rows where known) for the files matching pattern in folder."""
    recs = []
    for p in sorted(folder.glob(pattern)):
        if p.name == out_name:
            continue
        n = (rows or {}).get(p.name)
        if n is None and p.suffix == ".csv":
            with open(p, "rb") as f:
                n = sum(1 for _ in f) - 1
        if n is None and p.suffix == ".parquet":
            n = duckdb.sql(f"SELECT count(*) FROM '{p.as_posix()}'").fetchone()[0]
        recs.append(dict(file=p.name, rows=n, bytes=p.stat().st_size, sha256=sha256(p)))
    df = pd.DataFrame(recs)
    df.to_csv(folder / out_name, index=False)
    return df


def dax_reference(case="G01_total") -> dict:
    """Measure values exported from the Power BI model in Phase 2 (first row of a reference case)."""
    ref = json.loads((C.DAX_REF / f"{case}.json").read_text(encoding="utf-8"))
    return {c[2:-1]: v for c, v in zip(ref["columns"], ref["rows"][0]) if c.startswith("[@")}
