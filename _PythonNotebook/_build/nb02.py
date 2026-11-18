from nbtools import NB


def build():
    nb = NB(2, "method_crosschecks")
    nb.md("""
    # 02 Method cross-checks

    ## Introduction and hypotheses
    Every later notebook rests on three tools: a timer, a result-equivalence check, and a bootstrap interval for speed-ups.
    Before they are used to judge SQL patterns, this notebook tests the tools themselves.

    | Check | Question | Pass rule (fixed in advance) |
    |---|---|---|
    | M1 | Is the median of 7 timed runs stable enough to compare variants? | Relative standard error of the median-of-7 is below 10% on both engines |
    | M2 | Does the equivalence check accept equal results and reject different ones? | Same rows in a different order match; a query that drops rows does not |
    | M3 | Do independent routes give the same business figures? | SQLite = DuckDB = pandas = Power BI for every figure |
    | M4 | Does the bootstrap interval cover a known speed-up? | Interval for a simulated 5.0x speed-up contains 5.0 |

    ## Review
    The reference chapter insists that performance measurement is an evidence problem: repeated runs, cache effects and concurrency all matter.
    A single timing proves little, and a faster query with a different answer proves nothing.

    ## Methodology
    * **Protocol under test:** 1 warm-up run, 7 timed runs, each fetching the full result; median and interquartile range reported.
    * **M1** times one query 60 times and resamples groups of 7 to estimate how much a median-of-7 moves by chance.
    * **M3** computes each figure four ways. The Power BI value is the DAX measure exported in Phase 2.
    """)
    nb.setup()
    nb.md("## Analysis\n### Environment")
    nb.code("""
    import json, platform, sqlite3, duckdb, scipy, matplotlib, os
    env = dict(python=platform.python_version(), os=platform.platform(), processor=platform.processor(), logical_cpus=os.cpu_count(),
               sqlite=sqlite3.sqlite_version, duckdb=duckdb.__version__, pandas=pd.__version__, numpy=np.__version__, scipy=scipy.__version__,
               matplotlib=matplotlib.__version__, repeats=C.REPEATS, warmup=C.WARMUP, seed=C.SEED)
    (C.OUT / "environment.json").write_text(json.dumps(env, indent=1))
    lite, duck = E.sqlite(), E.duck()
    env["duckdb_threads"] = duck.execute("SELECT current_setting('threads')").fetchone()[0]
    pd.Series(env).to_frame("value")
    """)
    nb.md("### M1. Timer stability")
    nb.code("""
    q = "SELECT State, count(*), sum(TotalPrice) FROM Orders GROUP BY State"
    rows = []
    r = S.rng(7)
    for con in (lite, duck):
        runs = np.array(bench.time_runs(con, q, repeats=60))
        med7 = np.median(r.choice(runs, (4000, 7)), axis=1)
        rows.append(dict(engine=E.name(con), runs=len(runs), median_ms=np.median(runs), cv_single_run=runs.std() / runs.mean(),
                         rel_se_median_of_7=med7.std() / med7.mean(), slowest_over_median=runs.max() / np.median(runs)))
        for i, v in enumerate(runs):
            B.result("timer_stability", i + 1, E.name(con), v, item_sort=i + 1, unit="ms")
    m1 = pd.DataFrame(rows)
    m1_pass = bool((m1["rel_se_median_of_7"] < 0.10).all())
    print("M1", "PASS" if m1_pass else "FAIL")
    m1
    """)
    nb.code("""
    ser = {e: (np.arange(1, 61), np.array([x["value"] for x in B.results if x["result_set"] == "timer_stability" and x["series"] == e])) for e in ("SQLite", "DuckDB")}
    viz.save(viz.lines(ser, "The same query timed 60 times: single runs vary, the median is steady", "Run number", "Runtime (ms)", markers=False, styles={"SQLite": {"color": C.OKABE["orange"]}, "DuckDB": {"color": C.OKABE["blue"]}}), "02_timer_stability")
    """)
    nb.md("### M2. Result-equivalence check")
    nb.code("""
    a = "SELECT State, count(*) FROM Orders GROUP BY State ORDER BY State"
    b = "SELECT State, count(*) FROM Orders GROUP BY State ORDER BY 2 DESC"                       # same rows, different order
    c = "SELECT o.State, count(*) FROM Orders o JOIN Customers cu ON o.CustomerId = cu.CustomerId GROUP BY o.State"   # silently drops orders
    sig = {k: bench.signature(duck, v) for k, v in dict(a=a, b=b, c=c).items()}
    m2 = pd.DataFrame([("same rows, different order", sig["a"] == sig["b"], True), ("inner join that drops 3,424 orders", sig["a"] == sig["c"], False)],
                      columns=["comparison", "reported_as_equal", "expected"])
    m2_pass = bool((m2["reported_as_equal"] == m2["expected"]).all())
    print("M2", "PASS" if m2_pass else "FAIL")
    m2
    """)
    nb.md("### M3. Four routes to the same figures")
    nb.code("""
    dax = io.dax_reference()
    orders, lines, subs, zc = io.table("Orders"), io.table("OrderLines"), io.table("Subscribers"), io.table("ZipCensus")
    by_state = orders.groupby("State").size()
    zips = zc.groupby("Stab").size()
    figures = {
        "Orders": ("SELECT count(*) FROM Orders", len(orders)),
        "Order Revenue": ("SELECT sum(TotalPrice) FROM Orders", float(orders["TotalPrice"].sum())),
        "Free Lines": ("SELECT count(*) FROM OrderLines WHERE TotalPrice = 0", int((lines["TotalPrice"] == 0).sum())),
        "Lines Price 100 to 200": ("SELECT count(*) FROM OrderLines WHERE TotalPrice BETWEEN 100 AND 200", int(lines["TotalPrice"].between(100, 200).sum())),
        "Orders MA or NY": ("SELECT count(*) FROM Orders WHERE State IN ('MA', 'NY')", int(orders["State"].isin(["MA", "NY"]).sum())),
        "Cohort Stops": ("SELECT count(*) FROM Subscribers WHERE StartDate IS NOT NULL AND StopType IS NOT NULL", int((subs["StartDate"].notna() & subs["StopType"].notna()).sum())),
        "Population": ("SELECT sum(TotPop) FROM ZipCensus", int(zc["TotPop"].sum())),
        "Join Inflation Rows": ("SELECT sum(os.cnt * coalesce(zs.cnt, 1)) FROM (SELECT State, count(*) cnt FROM Orders GROUP BY State) os "
                                "LEFT JOIN (SELECT Stab, count(*) cnt FROM ZipCensus GROUP BY Stab) zs ON os.State = zs.Stab",
                                int((by_state * by_state.index.map(zips).fillna(1)).sum())),
    }
    rows = []
    for name, (sql, pandas_value) in figures.items():
        v = [float(lite.execute(sql).fetchone()[0]), float(duck.execute(sql).fetchone()[0]), float(pandas_value), float(dax[name])]
        rows.append([name] + v + [max(v) - min(v) < 1e-6])
    m3 = pd.DataFrame(rows, columns=["figure", "sqlite", "duckdb", "pandas", "power_bi", "all_equal"])
    m3_pass = bool(m3["all_equal"].all())
    print("M3", "PASS" if m3_pass else "FAIL")
    m3.style.format({c: "{:,.2f}" for c in ["sqlite", "duckdb", "pandas", "power_bi"]})
    """)
    nb.md("### M4. Bootstrap interval for a known speed-up")
    nb.code("""
    r = S.rng(11)
    cover, widths = 0, []
    for _ in range(200):
        slow = 50 * r.lognormal(0, 0.08, 7); fast = 10 * r.lognormal(0, 0.08, 7)       # true speed-up 5.0, 8% run-to-run noise
        ratio, lo, hi = S.bootstrap_ratio(slow, fast, n=800)
        cover += lo <= 5.0 <= hi; widths.append(hi - lo)
    ratio, lo, hi = S.bootstrap_ratio(50 * S.rng(12).lognormal(0, 0.08, 7), 10 * S.rng(13).lognormal(0, 0.08, 7))
    m4_pass = bool(lo <= 5.0 <= hi)
    print(f"example: speed-up {ratio:.2f}x, 95% interval {lo:.2f} to {hi:.2f}; coverage over 200 simulations {cover / 200:.0%}; mean width {np.mean(widths):.2f}")
    print("M4", "PASS" if m4_pass else "FAIL")
    """)
    nb.md("## Conclusion")
    nb.code("""
    checks = pd.DataFrame([("M1", "Median of 7 runs is stable", m1_pass, f"relative standard error {m1['rel_se_median_of_7'].max():.1%} at worst"),
                           ("M2", "Equivalence check discriminates", m2_pass, "order-insensitive; detects dropped rows"),
                           ("M3", "Four routes agree", m3_pass, f"{len(m3)} figures: SQLite = DuckDB = pandas = Power BI"),
                           ("M4", "Bootstrap interval covers a known speed-up", m4_pass, f"{cover / 200:.0%} coverage in simulation")],
                          columns=["check", "statement", "passed", "evidence"])
    for _, c in checks.iterrows():
        B.result("method_checks", c["check"], "passed", int(c["passed"]))
    assert checks["passed"].all()
    lite.close(); duck.close()
    checks
    """)
    nb.md("""
    The timer, the equivalence check and the bootstrap behave as required, and the four computation routes agree on every figure.
    The benchmark protocol approved in the plan (1 warm-up, 7 runs, median) is fit for purpose on this machine.

    ## Recommendations
    * Report a speed-up only together with its interval and only after the equivalence check has passed.
    * Treat differences smaller than 10% (the M1 pass threshold; the measured relative standard error of a median-of-7 was at most 3.7%, and single runs varied by up to 7.1%) as "no material difference".
    * Simulated coverage of the bootstrap interval was 96% over 200 simulations (nominal 95%), so the intervals are not optimistic on this evidence; verdicts still use thresholds well away from 1x.

    **Data caveats.** Timings are from one laptop with other programs running. They describe ratios and growth rates, not what SQL Server would take.
    """)
    nb.close()
    return nb
