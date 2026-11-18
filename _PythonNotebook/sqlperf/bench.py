"""Benchmark harness: repeatable timings, result-equivalence checks, and a per-notebook collector.

Protocol: WARMUP discarded run(s), then REPEATS timed runs; each run executes the statement and fetches the
whole result. A variant whose first timed run exceeds SLOW_MS is timed with SLOW_REPEATS runs. The median and
interquartile range are reported; every individual run is kept.
"""
from __future__ import annotations
import hashlib
import time
import numpy as np
import pandas as pd
from . import config as C
from . import engines as E
from . import stats as S


import json
import os

# ---------------------------------------------------------------------------------------------------------------
# Timing log and replay. Every timing taken by a notebook is logged, in order, to outputs	imings_NN.json.
# With SQLPERF_REPLAY=1 the notebook re-executes everything (queries, equivalence checks, plans, statistics, figures)
# but takes its timings from that log instead of the clock, so text and figures can be revised without the
# numbers changing. A replay fails if the sequence of timed statements differs from the recorded one.
REPLAY = os.environ.get("SQLPERF_REPLAY") == "1"
_LOG = {"nb": None, "calls": [], "pos": 0}


def _start_log(nb):
    path = C.OUT / f"timings_{nb:02d}.json"
    if REPLAY:
        if not path.exists():
            raise FileNotFoundError(f"replay requested but {path.name} does not exist; run without SQLPERF_REPLAY first")
        _LOG.update(nb=nb, calls=json.loads(path.read_text(encoding="utf-8")), pos=0)
    else:
        _LOG.update(nb=nb, calls=[], pos=0)


def _save_log():
    if _LOG["nb"] is None:
        return
    if REPLAY:
        assert _LOG["pos"] == len(_LOG["calls"]), f"replay used {_LOG['pos']} of {len(_LOG['calls'])} recorded timings"
    else:
        (C.OUT / f"timings_{_LOG['nb']:02d}.json").write_text(json.dumps(_LOG["calls"]), encoding="utf-8")


def timed(key, fn):
    """Run fn() and log its result (a list of milliseconds) under key; in replay mode return the logged value."""
    key = " ".join(str(key).split())[:300]
    if REPLAY:
        rec = _LOG["calls"][_LOG["pos"]]
        assert rec["key"] == key, f"replay out of step: expected {rec['key'][:80]!r}, got {key[:80]!r}"
        _LOG["pos"] += 1
        return list(rec["ms"])
    out = [float(v) for v in fn()]
    _LOG["calls"].append({"key": key, "ms": out})
    return out


def time_runs(con, sql, repeats=None, warmup=None):
    return timed(f"{E.name(con)} | {sql}", lambda: _time_runs(con, sql, repeats, warmup))


def _time_runs(con, sql, repeats=None, warmup=None):
    repeats = C.REPEATS if repeats is None else repeats
    warmup = C.WARMUP if warmup is None else warmup
    for _ in range(warmup):
        con.execute(sql).fetchall()
    runs = []
    while len(runs) < repeats:
        t = time.perf_counter()
        con.execute(sql).fetchall()
        runs.append((time.perf_counter() - t) * 1000.0)
        if len(runs) == 1 and runs[0] > C.SLOW_MS:
            repeats = min(repeats, C.SLOW_REPEATS)
    return runs


_ISO_DAY = __import__("re").compile(r"^\d{4}-\d{2}-\d{2}$")


def _num(x):
    x = float(x) + 0.0
    return "n:" + format(x, ".10g")                    # 10 significant digits, relative to the value's size


def _norm(v):
    """Canonical text for one result value. Numbers (int, float, Decimal) compare by value to 10 significant digits;
    dates compare as ISO days whether returned as date objects or as 'YYYY-MM-DD' text; other text compares exactly."""
    import datetime as _dt
    from decimal import Decimal
    if v is None:
        return "\x00"
    if isinstance(v, bool):
        return "b:" + str(v)
    if isinstance(v, (int, float, Decimal)):
        return _num(v)
    if isinstance(v, _dt.datetime):
        return "d:" + v.isoformat()
    if isinstance(v, _dt.date):
        return "d:" + v.isoformat()
    s = str(v)
    if _ISO_DAY.match(s):
        return "d:" + s
    return "s:" + s


def signature(con, sql):
    """(row count, order-independent checksum) of a query result."""
    rows = con.execute(sql).fetchall()
    keys = sorted("\x1f".join(_norm(v) for v in r) for r in rows)
    h = hashlib.md5()
    for k in keys:
        h.update(k.encode("utf-8", "replace")); h.update(b"\n")
    return len(rows), h.hexdigest()[:12]


class Bench:
    """Collects benchmark rows, hypothesis verdicts and analytical results for one notebook."""

    def __init__(self, nb: int):
        self.nb = nb
        _start_log(nb)
        self.rows, self.runs, self.hyp, self.results = [], [], [], []

    # ---------------------------------------------------------------- benchmarks
    def compare(self, pattern, test, con, variants, n_rows=None, check=True, repeats=None, note=""):
        """Time each variant of one test on one engine.

        variants: {label: (role, sql)}; role is 'naive', 'tuned' or 'alt'. The first variant is the reference
        for the equivalence check. Returns one row per variant.
        """
        eng = E.name(con)
        ref_sig, out = None, []
        for label, (role, sql) in variants.items():
            sig = signature(con, sql) if check else (None, None)
            if ref_sig is None:
                ref_sig = sig
            runs = time_runs(con, sql, repeats)
            q1, med, q3 = np.percentile(runs, [25, 50, 75])
            row = dict(notebook=self.nb, pattern_no=pattern, test=test, variant=label, variant_type=role, engine=eng,
                       n_rows=n_rows, runs=len(runs), median_ms=med, iqr_ms=q3 - q1, min_ms=min(runs),
                       result_rows=sig[0], checksum=sig[1], result_match=(sig == ref_sig) if check else None,
                       plan_type=E.plan_type(con, sql), note=note)
            out.append(row); self.rows.append(row)
            self.runs += [dict(notebook=self.nb, pattern_no=pattern, test=test, variant=label, engine=eng, n_rows=n_rows, run=i + 1, ms=r)
                          for i, r in enumerate(runs)]
        return pd.DataFrame(out)[["test", "engine", "variant", "variant_type", "median_ms", "iqr_ms", "runs", "result_rows", "result_match", "plan_type"]]

    def runs_of(self, test, variant, engine, n_rows=None):
        return [r["ms"] for r in self.runs if r["test"] == test and r["variant"] == variant and r["engine"] == engine
                and (n_rows is None or r["n_rows"] == n_rows)]

    def speedup(self, test, naive, tuned, engine, n_rows=None):
        """Median(naive) / median(tuned) with a bootstrap 95% interval."""
        a, b = self.runs_of(test, naive, engine, n_rows), self.runs_of(test, tuned, engine, n_rows)
        ratio, lo, hi = S.bootstrap_ratio(a, b)
        return dict(test=test, engine=engine, naive=naive, tuned=tuned, speedup=ratio, ci_low=lo, ci_high=hi)

    def speedups(self, specs):
        """specs: iterable of (test, naive, tuned, engine)."""
        return pd.DataFrame([self.speedup(*s) for s in specs])

    def headline(self, pattern, sp, label):
        """Record the headline naive-to-recommended speed-up of a code pattern (used by the pattern scorecard)."""
        self.results = [r for r in self.results if not (r["result_set"] == "pattern_headline" and r["item"] == str(pattern))]
        for i, k in enumerate(("speedup", "ci_low", "ci_high")):
            self.result("pattern_headline", pattern, k, sp[k], item_sort=pattern, series_sort=i + 1, unit=label)

    def bench_frame(self):
        return pd.DataFrame(self.rows)

    # ---------------------------------------------------------------- findings
    def hypothesis(self, hid, pillar, statement, rule, statistic, verdict, evidence):
        assert verdict in ("Supported", "Partly supported", "Rejected"), verdict
        self.hyp = [h for h in self.hyp if h["id"] != hid]
        self.hyp.append(dict(id=hid, pillar=pillar, statement=statement, decision_rule=rule, statistic=statistic,
                             verdict=verdict, evidence=evidence, notebook=self.nb))
        return pd.DataFrame(self.hyp)[["id", "statement", "decision_rule", "statistic", "verdict"]]

    def result(self, result_set, item, series, value, item_sort=None, series_sort=None, unit=""):
        self.results.append(dict(result_set=result_set, item=str(item), series=str(series), value=None if value is None else float(value),
                                 item_sort=item_sort, series_sort=series_sort, unit=unit, notebook=self.nb))

    def results_from(self, result_set, df, item_col, series_cols, unit="", item_sort_col=None):
        for i, (_, r) in enumerate(df.iterrows()):
            for j, s in enumerate(series_cols):
                self.result(result_set, r[item_col], s, r[s], item_sort=int(r[item_sort_col]) if item_sort_col else i + 1, series_sort=j + 1, unit=unit)

    def clear(self):
        for name_ in ("bench", "runs", "hyp", "results"):
            (C.OUT / f"{name_}_{self.nb:02d}.csv").unlink(missing_ok=True)

    def save(self):
        _save_log()
        tag = f"{self.nb:02d}"
        for name_, data in (("bench", self.rows), ("runs", self.runs), ("hyp", self.hyp), ("results", self.results)):
            path = C.OUT / f"{name_}_{tag}.csv"
            if data:
                pd.DataFrame(data).to_csv(path, index=False, encoding="utf-8")
            elif path.exists():
                path.unlink()
        return {k: len(v) for k, v in (("bench", self.rows), ("runs", self.runs), ("hyp", self.hyp), ("results", self.results))}


def verdict(supported: bool, partly: bool = False) -> str:
    return "Supported" if supported else ("Partly supported" if partly else "Rejected")
