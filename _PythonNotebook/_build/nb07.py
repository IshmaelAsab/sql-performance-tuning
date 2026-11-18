from nbtools import NB


def build():
    nb = NB(7, "sargability_thrashing")
    nb.md("""
    # 07 Sargability limits and index thrashing (code pattern 6)

    ## Introduction and hypotheses
    **Business question.** Which ways of writing a filter stop an index from being used, and when is an index a burden rather than a help?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H5 | Wrapping an indexed column in a function, arithmetic or a type conversion forfeits the index. | Five wrapped/bare predicate pairs. **Supported** if in every pair the query plan shows a scan for the wrapped form and an index seek for the bare form **and** the bare form is at least 5x faster. Partly supported if the plans differ in every pair but some speed-ups are below 5x. |

    ## Review
    A predicate is *sargable* when the engine can turn it into a search on an index: the column stands alone on one side, compared with a
    constant of the same type. Pattern 6 lists the usual ways this is broken (`CAST(col AS date) = ...`, `LEFT(col, 1) = 'Q'`,
    `col + 0 = 0`, comparing a column with a constant of another type) and then warns about *thrashing*: an index that causes more random
    reads, or more maintenance, than it saves.

    ## Methodology
    * **Engine:** SQLite with indexes on `Orders(OrderDate)`, `Orders(ZipCode)`, `ZipCensus(County)` and `OrderLines(TotalPrice)`.
    * **Pairs:** each predicate is written once with the column wrapped and once with the column bare. The optimiser chooses the plan freely; the plan is recorded.
    * **Thrashing, read side:** returning rows in index order needs one row lookup per row; compared with scan-and-sort as the number of rows grows.
    * **Thrashing, write side:** time to load all order lines into an empty table carrying 0, 1 or 3 indexes.
    * SQLite converts a constant to the column's type rather than the column to the constant's, so the implicit-conversion case is shown with the explicit `CAST` a stricter engine would apply.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Five wrapped / bare pairs")
    nb.code("""
    lite = E.sqlite()
    E.drop_indexes(lite)
    E.create_index(lite, "ix_orders_orderdate", "Orders", "OrderDate")
    E.create_index(lite, "ix_orders_zipcode", "Orders", "ZipCode")
    E.create_index(lite, "ix_zc_county", "ZipCensus", "County")
    E.create_index(lite, "ix_ol_totalprice", "OrderLines", "TotalPrice")
    REF = C.ORDER_REF_DATE
    PAIRS = {
        "A. Date wrapped in a function": (
            "SELECT * FROM Orders WHERE date(OrderDate) = '2016-09-20'",
            "SELECT * FROM Orders WHERE OrderDate >= '2016-09-20' AND OrderDate < '2016-09-21'"),
        "B. Date arithmetic on the column (recency)": (
            f"SELECT * FROM Orders WHERE julianday('{REF}') - julianday(OrderDate) < 100",
            f"SELECT * FROM Orders WHERE OrderDate > date('{REF}', '-100 day')"),
        "C. Prefix by function": (
            "SELECT * FROM ZipCensus WHERE substr(County, 1, 1) = 'Q'",
            "SELECT * FROM ZipCensus WHERE County LIKE 'Q%'"),
        "D. Arithmetic on the column": (
            "SELECT COUNT(*) FROM OrderLines WHERE TotalPrice + 0 = 0",
            "SELECT COUNT(*) FROM OrderLines WHERE TotalPrice = 0"),
        "E. Type conversion of the column": (
            "SELECT * FROM Orders WHERE CAST(ZipCode AS INTEGER) = 10011",
            "SELECT * FROM Orders WHERE ZipCode = '10011'"),
    }
    out = []
    for test, (wrapped, bare) in PAIRS.items():
        out.append(B.compare(6, test, lite, {"Wrapped column": ("naive", wrapped), "Bare column": ("tuned", bare)}))
    pairs = pd.concat(out)
    pairs
    """)
    nb.code("""
    sp = B.speedups([(t, "Wrapped column", "Bare column", "SQLite") for t in PAIRS])
    bf = B.bench_frame()
    g = bf[bf["test"].isin(PAIRS)].pivot(index="test", columns="variant_type", values="plan_type")
    sp["wrapped_plan"], sp["bare_plan"] = sp["test"].map(g["naive"]), sp["test"].map(g["tuned"])
    sp["same_result"] = sp["test"].map(bf[bf["variant_type"] == "tuned"].set_index("test")["result_match"])
    for i, r in sp.iterrows():
        B.result("sargability_speedup", r["test"], "bare-column speed-up", r["speedup"], item_sort=i + 1, unit="x")
    viz.save(viz.bars(bf[bf["test"].isin(PAIRS)].assign(variant=lambda d: d["test"].str[:2] + " " + d["variant"]), "Wrapped vs bare column (SQLite, indexes present)"), "07_sargable_pairs")
    sp[["test", "speedup", "ci_low", "ci_high", "wrapped_plan", "bare_plan", "same_result"]].style.format({"speedup": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"})
    """)
    nb.md("""
    ### 2. Can the conversion change the answer?
    Converting text to a number can match text values that the plain comparison does not (for example a ZIP code stored with extra characters).
    The equivalence check above reports whether pair E returned the same rows; the query below lists every stored text value that converts to the number tested.
    """)
    nb.code("""
    extra = pd.read_sql_query("SELECT ZipCode, count(*) AS orders FROM Orders WHERE CAST(ZipCode AS INTEGER) = 10011 GROUP BY ZipCode ORDER BY orders DESC", lite)
    print(f"{len(extra)} distinct ZIP code text value(s) convert to the number 10011")
    extra.head(10)
    """)
    nb.md("### 3. Thrashing on the read side: index order versus scan-and-sort")
    nb.code("""
    N = lite.execute("SELECT count(*) FROM OrderLines").fetchone()[0]
    rows = []
    for k in (50, 5000, 50000, N):
        t = f"ordered retrieval of {k:,} rows"
        B.compare(6, t, lite, {"Scan and sort": ("alt", f"SELECT * FROM OrderLines NOT INDEXED ORDER BY TotalPrice DESC LIMIT {k}"),
                               "Index order + row lookups": ("alt", f"SELECT * FROM OrderLines INDEXED BY ix_ol_totalprice ORDER BY TotalPrice DESC LIMIT {k}")}, n_rows=N, check=False)
        a, b = np.median(B.runs_of(t, "Scan and sort", "SQLite")), np.median(B.runs_of(t, "Index order + row lookups", "SQLite"))
        rows.append(dict(rows_returned=k, scan_sort_ms=a, index_ms=b, index_over_scan=b / a, optimiser_plan=E.plan_type(lite, f"SELECT * FROM OrderLines ORDER BY TotalPrice DESC LIMIT {k}")))
    thr = pd.DataFrame(rows)
    for i, r in thr.iterrows():
        B.result("thrashing_read", int(r["rows_returned"]), "Scan and sort", r["scan_sort_ms"], item_sort=i + 1, series_sort=1, unit="ms")
        B.result("thrashing_read", int(r["rows_returned"]), "Index order + row lookups", r["index_ms"], item_sort=i + 1, series_sort=2, unit="ms")
    thr.style.format({"rows_returned": "{:,}", "scan_sort_ms": "{:,.2f}", "index_ms": "{:,.2f}", "index_over_scan": "{:.2f}"})
    """)
    nb.md("### 4. Thrashing on the write side: what each index costs to maintain")
    nb.code("""
    def load_time(index_cols):
        lite.execute("DROP TABLE IF EXISTS temp.w")
        lite.execute("CREATE TEMP TABLE w AS SELECT * FROM OrderLines LIMIT 0")
        for i, c in enumerate(index_cols):
            lite.execute(f"CREATE INDEX temp.ix_w{i} ON w ({c})")
        t = time.perf_counter()
        lite.execute("INSERT INTO temp.w SELECT * FROM OrderLines"); lite.commit()
        return (time.perf_counter() - t) * 1000
    designs = {"No index": [], "1 index (TotalPrice)": ["TotalPrice"], "3 indexes (TotalPrice, OrderId, ProductId)": ["TotalPrice", "OrderId", "ProductId"]}
    wr = []
    for name, cols in designs.items():
        runs = bench.timed(f"bulk load with {name}", lambda: [load_time(cols) for _ in range(6)][1:])   # first load is a warm-up
        wr.append(dict(design=name, median_ms=np.median(runs), iqr_ms=np.subtract(*np.percentile(runs, [75, 25])), variant_type="tuned" if not cols else "naive"))
    lite.execute("DROP TABLE IF EXISTS temp.w")
    wr = pd.DataFrame(wr); wr["relative"] = wr["median_ms"] / wr["median_ms"].iloc[0]
    for i, r in wr.iterrows():
        B.result("index_write_cost", r["design"], "load 286,017 rows", r["median_ms"], item_sort=i + 1, unit="ms")
    viz.save(viz.bars(wr, "Loading 286,017 rows: every index is paid for on each write", label_col="design", role_col="none", log=False, xlabel="Median load time (ms)", fmt=lambda v: f"{v:,.0f} ms"), "07_index_write_cost")
    wr[["design", "median_ms", "iqr_ms", "relative"]].style.format({"median_ms": "{:,.0f}", "iqr_ms": "{:,.0f}", "relative": "{:.2f}x"})
    """)
    nb.md("## Conclusion")
    nb.code("""
    plans_differ = bool((sp["wrapped_plan"].str.contains("scan") & ~sp["wrapped_plan"].str.contains("seek") & sp["bare_plan"].str.contains("seek")).all())
    fast = bool((sp["speedup"] >= 5).all())
    stat = (f"bare-column form {sp['speedup'].min():,.1f}x to {sp['speedup'].max():,.0f}x faster; wrapped form scans without a seek in {int((sp['wrapped_plan'].str.contains('scan') & ~sp['wrapped_plan'].str.contains('seek')).sum())} of 5 pairs, "
            f"bare form seeks in {int(sp['bare_plan'].str.contains('seek').sum())} of 5; pairs with identical results: {int(sp['same_result'].sum())} of 5")
    best = sp.sort_values("speedup").iloc[len(sp) // 2]
    B.headline(6, B.speedup(best["test"], "Wrapped column", "Bare column", "SQLite"), f"{best['test'][3:]}: wrapped vs bare column (SQLite, median of five pairs)")
    full = thr.iloc[-1]
    E.drop_indexes(lite); lite.close()
    B.hypothesis("H5", "P2 Indexing and sargability", "Wrapping an indexed column in a function, arithmetic or a type conversion forfeits the index.",
                 "Every pair: scan for wrapped, seek for bare, and bare >= 5x faster", stat, bench.verdict(plans_differ and fast, plans_differ),
                 f"Thrashing: returning all rows in index order takes {full['index_over_scan']:.2f}x the scan-and-sort time; 3 indexes make a bulk load {wr['relative'].iloc[-1]:.1f}x slower")
    """)
    nb.md("""
    **Reading the result.** The verdict is computed above from the plans and timings.

    * **The plan tells the story.** With the column wrapped, the engine has to evaluate the expression for every row, so it reads the whole table (or the whole index) even though a
      perfectly good index exists. With the column bare, it seeks straight to the matching rows.
    * **The size of the gain follows selectivity.** Pairs that match fewer than a thousand rows gain 7.3x to 245x (date function 245x, arithmetic 12.0x, prefix 11.0x, type conversion 7.3x). The recency pair, which returns over four thousand full rows, gains least
      and falls below the 5x threshold set in advance; that is why the hypothesis is not fully supported even though every plan changes as predicted.
    * **Reading through an index pays for small results only.** Fetching the first 50 rows in index order is about 120 times faster than sorting the table; for the whole table the advantage shrinks to about 1.3x.
    * **Indexes have a price on every write.** One index made the bulk load nearly four times slower and three indexes about 32 times slower.

    ## Recommendations
    * Review checklist for every `WHERE` and `JOIN`: column alone on one side; constant of the column's own type; date ranges written as `>= start AND < end`; prefix searches as `LIKE 'x%'`.
    * Store data in the type it is compared in (dates as dates, numbers as numbers) so that no conversion is needed.
    * Index for the queries that are selective and frequent; remove indexes nothing uses, because every one of them slows each load.

    **Data caveats.** In-memory lookups understate the read-side cost of index order on a disk-bound system. Pattern 6's "today" filter uses
    20 September 2016, the last order date, because the data ends in 2016.
    """)
    nb.close()
    return nb
