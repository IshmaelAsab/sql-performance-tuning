"""Reconcile the Python engine against the DAX reference results, cell by cell.

    py -3.12 validate.py            # prints the scorecard and writes results\\*.csv

A cell is one measure in one filter context (one row of one reference case).
Numeric tolerance: |python - dax| <= 1e-9 * max(1, |dax|). Text, dates and BLANK must match exactly.
"""
from __future__ import annotations
import datetime as dt
import json
import time
from decimal import Decimal
from pathlib import Path
import numpy as np
import pandas as pd

import pipeline
from cases import CASES, SAMPLE_ORDERS, parse_measures
from dax_engine import Engine, MEASURES

HERE = Path(__file__).resolve().parent
REF = HERE / "reference"
RES = HERE / "results"
TOL = 1e-9


def parse_ref(v, typ):
    if v is None:
        return None
    if typ == "int64":
        return int(v)
    if typ == "double":
        return float(v)
    if typ == "decimal":
        return Decimal(v)
    if typ == "datetime":
        return dt.datetime.fromisoformat(v).date()
    return v


def same(py, ref):
    if py is None or ref is None:
        return py is None and ref is None, None
    if isinstance(ref, str) or isinstance(py, str):
        return py == ref, None
    if isinstance(ref, dt.date) or isinstance(py, dt.date):
        return py == ref, None
    a, b = float(py), float(ref)
    diff = abs(a - b)
    return diff <= TOL * max(1.0, abs(b)), diff


def split_col(name):            # "Calendar[Year]" -> ("Calendar", "Year")
    t, c = name.split("[", 1)
    return t.strip("'"), c[:-1]


def case_context(E, case, key_cols, key_vals):
    ctx = E.empty
    for (t, c), vals in case["filters"].items():
        vals = SAMPLE_ORDERS if vals == "SAMPLE" else vals
        ctx = ctx.set(t, c, E.allow_values(t, c, vals))
    for (t, c), v in zip(key_cols, key_vals):
        ctx = ctx.keep(t, c, E.allow_values(t, c, [v]))
    return ctx


def run(verbose=True):
    t0 = time.time()
    tables = pipeline.build()
    E = Engine(tables)
    catalog = parse_measures()
    names = [m["name"] for m in catalog]
    missing = [n for n in names if n not in MEASURES]
    extra = [n for n in MEASURES if n not in names]
    records = []
    for case in CASES:
        ref = json.loads((REF / "results" / f"{case['id']}.json").read_text(encoding="utf-8"))
        cols, types = ref["columns"], ref["types"]
        key_idx = [i for i, c in enumerate(cols) if not c.startswith("[@")]
        key_cols = [split_col(cols[i]) for i in key_idx]
        m_idx = {c[2:-1]: i for i, c in enumerate(cols) if c.startswith("[@")}
        for row in ref["rows"]:
            key_vals = [parse_ref(row[i], types[i]) for i in key_idx]
            ctx = case_context(E, case, key_cols, key_vals)
            for name in names:
                r = parse_ref(row[m_idx[name]], types[m_idx[name]])
                try:
                    p = E.m(name, ctx) if name in MEASURES else "<not implemented>"
                except Exception as ex:      # an engine error is a failure, never a skip
                    p = f"<error {type(ex).__name__}: {ex}>"
                ok, diff = same(p, r)
                records.append(dict(case=case["id"], key=" | ".join("" if v is None else str(v) for v in key_vals) or "(total)",
                                    measure=name, dax=r, python=p, abs_diff=diff, passed=bool(ok)))
        if verbose:
            n = sum(1 for x in records if x["case"] == case["id"]); f = sum(1 for x in records if x["case"] == case["id"] and not x["passed"])
            print(f"{case['id']:28s} {len(ref['rows']):4d} rows {n:6d} cells {f:5d} failed  [{time.time()-t0:5.0f}s]", flush=True)
    df = pd.DataFrame(records)
    folder = {m["name"]: m["displayFolder"] for m in catalog}
    df["folder"] = df["measure"].map(folder)
    return df, catalog, missing, extra, tables


def write_results(df, catalog, missing, extra):
    RES.mkdir(exist_ok=True)
    by_m = df.groupby(["folder", "measure"]).agg(cells=("passed", "size"), passed=("passed", "sum"),
                                                 non_blank_cells=("dax", lambda s: int(s.notna().sum())),
                                                 max_abs_diff=("abs_diff", "max")).reset_index()
    by_m["failed"] = by_m["cells"] - by_m["passed"]
    by_m["status"] = np.where(by_m["failed"] == 0, "PASS", "FAIL")
    by_m.to_csv(RES / "scorecard_by_measure.csv", index=False)
    by_c = df.groupby("case").agg(cells=("passed", "size"), passed=("passed", "sum")).reset_index()
    by_c["failed"] = by_c["cells"] - by_c["passed"]
    by_c.to_csv(RES / "scorecard_by_case.csv", index=False)
    df[~df["passed"]].to_csv(RES / "discrepancy_log.csv", index=False)
    cov = pd.DataFrame({"measure": [m["name"] for m in catalog]})
    cov["folder"] = [m["displayFolder"] for m in catalog]
    cov["implemented_in_python"] = ~cov["measure"].isin(missing)
    cov = cov.merge(by_m[["measure", "cells", "non_blank_cells", "status"]], on="measure", how="left")
    cov.to_csv(RES / "coverage.csv", index=False)
    summary = dict(measures_in_model=len(catalog), measures_implemented=len(catalog) - len(missing), measures_passing=int((by_m["status"] == "PASS").sum()),
                   cases=int(df["case"].nunique()), cells=int(len(df)), cells_passed=int(df["passed"].sum()), cells_failed=int((~df["passed"]).sum()),
                   tolerance=TOL, max_abs_diff=float(df["abs_diff"].max()), python_only_measures=extra,
                   run_utc=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"))
    (RES / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return by_m, by_c, summary


if __name__ == "__main__":
    df, catalog, missing, extra, _ = run()
    by_m, by_c, summary = write_results(df, catalog, missing, extra)
    print(json.dumps(summary, indent=1))
    bad = df[~df["passed"]]
    if len(bad):
        print(bad.groupby("measure").size().sort_values(ascending=False).to_string())
        print(bad.groupby("measure").head(3)[["case", "key", "measure", "dax", "python"]].to_string(max_colwidth=70))
