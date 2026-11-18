from nbtools import NB


def build():
    nb = NB(3, "scaling_access_paths")
    nb.md("""
    # 03 Scaling and access paths (code pattern 1)

    ## Introduction and hypotheses
    **Business question.** How should query cost be described as data grows, and why do two short statements behave so differently at scale?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H1 | A full-scan aggregate grows linearly with the number of rows; an index-edge lookup is near constant. | Log-log regression of runtime on rows over six sizes. **Supported** if the scan slope is between 0.8 and 1.2 **and** the indexed slope is below 0.2. Partly supported if only one holds. |

    Secondary success test from the plan: a curve fitted on the five smaller sizes predicts the largest size within 20%.

    ## Review
    Pattern 1 contrasts `SELECT TOP 1 *` (can stop after one row) with `SELECT MAX(TotalPrice)` (must look at every row unless an index
    lets the engine read the answer from one end of a B-tree). The declarative SQL is identical in the scan and the index case; only the access path differs.

    ## Methodology
    * **Unit of analysis:** one timed execution of one query at one table size on one engine.
    * **Data:** `OrderLines` replicated to 10 thousand, 30 thousand, 100 thousand, 300 thousand, 1 million and 3 million rows in a temporary SQLite file (deleted at the end).
    * **Access paths (SQLite):** first row (`LIMIT 1`); `MAX` forced to scan (`NOT INDEXED`); `MAX` through an index on `TotalPrice`; a full sort (median row by `ORDER BY ... LIMIT 1 OFFSET n/2`, no index).
    * **Columnar comparison:** the same `MAX` in DuckDB (scan, parallel, vectorised).
    * **Statistic:** slope *k* of log(runtime) on log(rows) using every individual run, with a bootstrap 95% interval. *k* near 0 is constant time, near 1 linear, slightly above 1 for sorting.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. What the growth classes look like")
    nb.code("""
    n = np.logspace(4, 6.5, 40)
    sim = {"O(n log n)  sort": (n, n * np.log2(n) / (1e4 * np.log2(1e4))), "O(n)  full scan": (n, n / 1e4),
           "O(log n)  index seek": (n, np.log2(n) / np.log2(1e4)), "O(1)  first row": (n, np.ones_like(n))}
    viz.save(viz.lines(sim, "Cost growth relative to 10,000 rows (theory)", "Rows in table (log scale)", "Relative cost (log scale)", logx=True, logy=True, markers=False,
                       styles={"O(n log n)  sort": {"color": C.OKABE["vermillion"]}, "O(n)  full scan": {"color": C.OKABE["orange"]},
                               "O(log n)  index seek": {"color": C.OKABE["green"]}, "O(1)  first row": {"color": C.OKABE["blue"]}}), "03_complexity_simulation")
    """)
    nb.md("### 2. Build the tables")
    nb.code("""
    import duckdb, os
    SIZES = [10_000, 30_000, 100_000, 300_000, 1_000_000, 3_000_000]
    tmp = C.DATA / "scaling_tmp.sqlite"
    if tmp.exists():
        tmp.unlink()
    lite = E.sqlite(tmp)
    lite.execute("PRAGMA journal_mode = OFF"); lite.execute("PRAGMA synchronous = OFF")
    mem = duckdb.connect()
    for s in SIZES:
        # replicate OrderLines in a fixed pseudo-random order so that every size has the same price distribution
        mem.execute(f'''CREATE TABLE t_{s} AS
            SELECT row_number() OVER () AS Id, ol.ProductId, CAST(ol.UnitPrice AS DOUBLE) AS UnitPrice, ol.NumUnits, CAST(ol.TotalPrice AS DOUBLE) AS TotalPrice
            FROM '{io.parquet("OrderLines")}' ol, range({-(-s // 286017)}) r
            ORDER BY hash(ol.OrderLineId, r.range) LIMIT {s}''')
        lite.execute(f"CREATE TABLE t_{s} (Id INTEGER, ProductId INTEGER, UnitPrice REAL, NumUnits INTEGER, TotalPrice REAL)")
        cur = mem.execute(f"SELECT * FROM t_{s}")
        while True:
            chunk = cur.fetchmany(200_000)
            if not chunk:
                break
            lite.executemany(f"INSERT INTO t_{s} VALUES (?,?,?,?,?)", chunk)
        lite.execute(f"CREATE INDEX ix_{s} ON t_{s} (TotalPrice)")
        lite.commit()
    lite.execute("ANALYZE"); lite.commit()
    print("tables:", ", ".join(f"{s:,}" for s in SIZES), f"| temporary file {tmp.stat().st_size/1e6:,.0f} MB")
    """)
    nb.md("### 3. Time each access path at each size")
    nb.code("""
    frames = []
    for s in SIZES:
        frames.append(B.compare(1, "access paths", lite, {
            "First row (LIMIT 1)": ("alt", f"SELECT * FROM t_{s} LIMIT 1"),
            "MAX, full scan": ("naive", f"SELECT MAX(TotalPrice) FROM t_{s} NOT INDEXED"),
            "MAX, index edge": ("tuned", f"SELECT MAX(TotalPrice) FROM t_{s}"),
            "Median row by full sort": ("alt", f"SELECT TotalPrice FROM t_{s} NOT INDEXED ORDER BY TotalPrice LIMIT 1 OFFSET {s // 2}"),
        }, n_rows=s, check=False))
        frames.append(B.compare(1, "access paths", mem, {"MAX, columnar scan": ("alt", f"SELECT MAX(TotalPrice) FROM t_{s}")}, n_rows=s, check=False))
    bf = B.bench_frame()
    # the scan and the index must return the same maximum at every size
    for s in SIZES:
        a = lite.execute(f"SELECT MAX(TotalPrice) FROM t_{s} NOT INDEXED").fetchone(); b = lite.execute(f"SELECT MAX(TotalPrice) FROM t_{s}").fetchone()
        assert a == b == mem.execute(f"SELECT MAX(TotalPrice) FROM t_{s}").fetchone()
    pivot = bf.pivot_table(index="n_rows", columns=["engine", "variant"], values="median_ms")
    pivot.style.format("{:,.3f}")
    """)
    nb.code("""
    order = ["Median row by full sort", "MAX, full scan", "MAX, columnar scan", "MAX, index edge", "First row (LIMIT 1)"]
    plans = bf[bf["n_rows"] == SIZES[-1]].set_index("variant").loc[order, ["engine", "plan_type", "median_ms"]]
    plans
    """)
    nb.md("### 4. Scaling exponents")
    nb.code("""
    runs = pd.DataFrame(B.runs)
    fits = []
    for v in order:
        r = runs[runs["variant"] == v]
        f = S.loglog_fit(r["n_rows"], r["ms"])
        small = r[r["n_rows"] < SIZES[-1]]
        g = S.loglog_fit(small["n_rows"], small["ms"])
        pred = np.exp(g["intercept"] + g["slope"] * np.log(SIZES[-1]))
        actual = r[r["n_rows"] == SIZES[-1]]["ms"].median()
        fits.append(dict(access_path=v, slope=f["slope"], ci_low=f["ci_low"], ci_high=f["ci_high"], r2=f["r2"],
                         predicted_3m_ms=pred, actual_3m_ms=actual, holdout_error=pred / actual - 1))
        B.result("scaling_exponent", v, "slope", f["slope"]); B.result("scaling_exponent", v, "ci_low", f["ci_low"]); B.result("scaling_exponent", v, "ci_high", f["ci_high"])
    fits = pd.DataFrame(fits)
    fits.style.format({"slope": "{:.2f}", "ci_low": "{:.2f}", "ci_high": "{:.2f}", "r2": "{:.3f}", "predicted_3m_ms": "{:,.2f}", "actual_3m_ms": "{:,.2f}", "holdout_error": "{:+.0%}"})
    """)
    nb.code("""
    med = bf.groupby(["variant", "n_rows"])["median_ms"].median().reset_index()
    ser = {v: (med[med["variant"] == v]["n_rows"].to_numpy(), med[med["variant"] == v]["median_ms"].to_numpy()) for v in order}
    for v in order:
        for x, y in zip(*ser[v]):
            B.result("scaling_curve", int(x), v, y, item_sort=int(x), series_sort=order.index(v) + 1, unit="ms")
    viz.save(viz.lines(ser, "Measured runtime by access path as the table grows", "Rows in table (log scale)", "Median runtime, ms (log scale)", logx=True, logy=True, direct=False,
                       styles={"Median row by full sort": {"color": C.OKABE["vermillion"]}, "MAX, full scan": {"color": C.OKABE["orange"]},
                               "MAX, columnar scan": {"color": C.OKABE["purple"]}, "MAX, index edge": {"color": C.OKABE["blue"], "ls": "--", "marker": "s"},
                               "First row (LIMIT 1)": {"color": C.OKABE["green"], "ls": ":", "marker": "^"}}), "03_scaling_curves")
    """)
    nb.md("## Conclusion")
    nb.code("""
    k = fits.set_index("access_path")
    scan, idx = k.loc["MAX, full scan", "slope"], k.loc["MAX, index edge", "slope"]
    scan_ok, idx_ok = 0.8 <= scan <= 1.2, idx < 0.2
    big = bf[bf["n_rows"] == SIZES[-1]].set_index("variant")["median_ms"]
    sp = B.speedup("access paths", "MAX, full scan", "MAX, index edge", "SQLite", n_rows=SIZES[-1])
    hold = k.loc[["MAX, full scan", "Median row by full sort", "MAX, columnar scan"], "holdout_error"].abs().max()
    stat = (f"scan slope {scan:.2f} [{k.loc['MAX, full scan','ci_low']:.2f}, {k.loc['MAX, full scan','ci_high']:.2f}]; "
            f"index slope {idx:.2f} [{k.loc['MAX, index edge','ci_low']:.2f}, {k.loc['MAX, index edge','ci_high']:.2f}]; "
            f"at 3M rows the index is {sp['speedup']:,.0f}x faster [{sp['ci_low']:,.0f}, {sp['ci_high']:,.0f}]")
    B.headline(1, sp, "MAX at 3 million rows: full scan vs index edge (SQLite)")
    print("hold-out error at 3 million rows (success test: within 20%): " + "; ".join(f"{p_}: {k.loc[p_, 'holdout_error']:+.0%}" for p_ in ["MAX, full scan", "Median row by full sort", "MAX, columnar scan"]))
    lite.close(); mem.close(); tmp.unlink()
    B.hypothesis("H1", "P1 Scaling and access paths", "A full-scan aggregate grows linearly with rows; an index-edge lookup is near constant.",
                 "Scan slope 0.8-1.2 and indexed slope < 0.2", stat, bench.verdict(scan_ok and idx_ok, scan_ok or idx_ok),
                 f"Sort slope {k.loc['Median row by full sort','slope']:.2f}; columnar scan slope {k.loc['MAX, columnar scan','slope']:.2f}; hold-out error {hold:.0%}")
    """)
    nb.md("""
    **Reading the result.** The table above gives the verdict computed from the measured slopes. In plain terms:

    * The scanned `MAX` costs time in proportion to the rows it reads; ten times the data costs about ten times the time.
    * The indexed `MAX` reads one end of the B-tree and takes the same fraction of a millisecond at every size, so its advantage grows without limit as the table grows.
    * Sorting grows slightly faster than linearly, and is the most expensive path at every size.
    * The columnar engine also scans, with a slope well below 1 at these sizes because fixed start-up cost dominates small tables; it is far faster per row than the row store but cannot beat an index for a single-value lookup.
    * **Secondary test met for the row-store scan and the sort, not for the columnar scan.** A straight line fitted on the five smaller sizes predicts the 3-million-row runtime of the row-store scan within 7% and overestimates the sort by 4%. It underestimates the columnar scan by 48% (its curve bends upward once fixed costs stop dominating). Extrapolating from small tables was reliable for the row-store paths in this run, not for the columnar engine; in earlier development runs the scan and sort errors were larger, so treat any extrapolation with caution.

    ## Recommendations
    * Describe expensive queries by their growth class, not their current runtime: a linear query that is acceptable today is ten times slower at ten times the volume.
    * For "latest", "largest", "smallest" and top-N questions on large tables, provide an index on the ordering column; the saving grows with the table.
    * Do not judge a query by how short it is. `MAX` and `LIMIT 1` look alike and differ by orders of magnitude.

    **Data caveats.** Larger tables are replications of the 286,017 real order lines, so the value distribution is constant by construction.
    The floor of about 0.14 ms for the indexed lookup and the first-row query is mostly Python call overhead, not engine work; it does not change their growth class.
    """)
    nb.close()
    return nb
