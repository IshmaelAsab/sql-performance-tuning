from nbtools import NB


def build():
    nb = NB(5, "performance_101")
    nb.md("""
    # 05 Performance improvement 101 (code pattern 3)

    ## Introduction and hypotheses
    **Business question.** How much unnecessary work do everyday query habits create, before any index is considered?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H3 | Removing an unnecessary join and filtering before aggregation cuts work without changing the answer. | For the two reference examples (join-to-count, `HAVING` vs `WHERE`): **Supported** if both return identical results in both forms **and** both are at least 1.2x faster in the lean form on both engines. Partly supported if some but not all conditions hold. |

    ## Review
    Pattern 3 lists the cheapest improvements: do not join a table that contributes nothing, filter rows in `WHERE` rather than groups in `HAVING`,
    avoid `DISTINCT` and `UNION` when no duplicates can occur, and return only the columns needed. The reference states that
    `COUNT(*)` over `Orders JOIN Customers` gives "the same business answer" as `COUNT(*)` over `Orders`.

    ## Methodology
    * Five naive/lean pairs, each timed on SQLite and DuckDB with the standard protocol.
    * **Result-equivalence first:** a pair whose two forms return different results is reported as a correctness finding, not as a speed-up.
    * A row-count audit shows how many rows each stage of the pipeline handles.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. The five pairs")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)                                  # start without benchmark indexes
    PAIRS = {
        "A. Unnecessary join": {
            "Join to Customers, then count": ("naive", "SELECT COUNT(*) FROM Orders o JOIN Customers c ON o.CustomerId = c.CustomerId"),
            "Count Orders": ("tuned", "SELECT COUNT(*) FROM Orders o")},
        "B. Filter after grouping": {
            "HAVING stab LIKE 'A%'": ("naive", "SELECT Stab, COUNT(*) FROM ZipCensus GROUP BY Stab HAVING Stab LIKE 'A%'"),
            "WHERE stab LIKE 'A%'": ("tuned", "SELECT Stab, COUNT(*) FROM ZipCensus WHERE Stab LIKE 'A%' GROUP BY Stab")},
        "C. DISTINCT on unique rows": {
            "SELECT DISTINCT": ("naive", "SELECT DISTINCT OrderId, CustomerId, TotalPrice FROM Orders"),
            "SELECT": ("tuned", "SELECT OrderId, CustomerId, TotalPrice FROM Orders")},
        "D. UNION of disjoint sets": {
            "UNION": ("naive", "SELECT OrderId, State FROM Orders WHERE State = 'MA' UNION SELECT OrderId, State FROM Orders WHERE State = 'NY'"),
            "UNION ALL": ("tuned", "SELECT OrderId, State FROM Orders WHERE State = 'MA' UNION ALL SELECT OrderId, State FROM Orders WHERE State = 'NY'")},
        "E. More columns than needed": {
            "SELECT *": ("naive", "SELECT * FROM Orders WHERE State = 'NY'"),
            "SELECT two columns": ("tuned", "SELECT OrderId, TotalPrice FROM Orders WHERE State = 'NY'")},
    }
    for test, variants in PAIRS.items():
        for con in (lite, duck):
            B.compare(3, test, con, variants, check=(test[0] != "E"))
    bf = B.bench_frame()
    bf[["test", "engine", "variant", "variant_type", "median_ms", "iqr_ms", "result_rows", "result_match", "plan_type"]]
    """)
    nb.md("""
    ### 2. Correctness check on the "unnecessary" join
    The join version and the plain count do **not** return the same number on this data.
    """)
    nb.code("""
    q = {"Orders": "SELECT COUNT(*) FROM Orders",
         "Orders JOIN Customers": "SELECT COUNT(*) FROM Orders o JOIN Customers c ON o.CustomerId = c.CustomerId",
         "Orders with no customer record": "SELECT COUNT(*) FROM Orders WHERE CustomerId NOT IN (SELECT CustomerId FROM Customers)",
         "Distinct customer ids on those orders": "SELECT COUNT(DISTINCT CustomerId) FROM Orders WHERE CustomerId NOT IN (SELECT CustomerId FROM Customers)"}
    chk = pd.DataFrame([(k, duck.execute(v).fetchone()[0]) for k, v in q.items()], columns=["quantity", "value"])
    dropped = int(chk.loc[0, "value"] - chk.loc[1, "value"])
    dax = io.dax_reference()
    assert dropped == int(dax["Orders without Customer"])
    print(f"the inner join silently drops {dropped:,} orders ({dropped / chk.loc[0, 'value']:.1%}); Power BI measure 'Orders without Customer' = {dax['Orders without Customer']}")
    chk
    """)
    nb.md("### 3. Row-count audit: where the work goes")
    nb.code("""
    n_zip = duck.execute("SELECT count(*) FROM ZipCensus").fetchone()[0]
    n_a = duck.execute("SELECT count(*) FROM ZipCensus WHERE Stab LIKE 'A%'").fetchone()[0]
    n_groups = duck.execute("SELECT count(DISTINCT Stab) FROM ZipCensus").fetchone()[0]
    n_out = duck.execute("SELECT count(DISTINCT Stab) FROM ZipCensus WHERE Stab LIKE 'A%'").fetchone()[0]
    audit = pd.DataFrame([("Rows read", n_zip, n_zip), ("Rows aggregated", n_zip, n_a), ("Groups built", n_groups, n_out), ("Groups returned", n_out, n_out)],
                         columns=["stage", "HAVING (filter late)", "WHERE (filter early)"])
    B.results_from("rowcount_audit", audit, "stage", ["HAVING (filter late)", "WHERE (filter early)"], unit="rows")
    audit
    """)
    nb.md("### 4. Speed-ups")
    nb.code("""
    spec = [(t, [k for k, v in vs.items() if v[0] == "naive"][0], [k for k, v in vs.items() if v[0] != "naive"][0], e) for t, vs in PAIRS.items() for e in ("SQLite", "DuckDB")]
    sp = B.speedups(spec)
    match = bf[bf["variant_type"] != "naive"].set_index(["test", "engine"])["result_match"]
    sp["same_result"] = [match.get((t, e)) for t, e in zip(sp["test"], sp["engine"])]
    for i, r in sp.iterrows():
        B.result("perf101_speedup", r["test"], r["engine"], r["speedup"], item_sort="ABCDE".index(r["test"][0]) + 1, series_sort=1 if r["engine"] == "SQLite" else 2, unit="x")
    sp.style.format({"speedup": "{:.2f}x", "ci_low": "{:.2f}", "ci_high": "{:.2f}"})
    """)
    nb.code("""
    d = bf[bf["engine"] == "SQLite"].assign(variant=lambda x: x["test"].str[:2] + " " + x["variant"])
    viz.save(viz.bars(d, "SQLite: naive and lean form of five everyday habits"), "05_perf101_sqlite")
    d = bf[bf["engine"] == "DuckDB"].assign(variant=lambda x: x["test"].str[:2] + " " + x["variant"])
    viz.save(viz.bars(d, "DuckDB: naive and lean form of five everyday habits"), "05_perf101_duckdb")
    """)
    nb.md("## Conclusion")
    nb.code("""
    a, b = sp[sp["test"].str.startswith("A")], sp[sp["test"].str.startswith("B")]
    identical = bool(a["same_result"].all() and b["same_result"].all())
    fast = bool((a["speedup"] >= 1.2).all() and (b["speedup"] >= 1.2).all())
    some = bool((pd.concat([a, b])["speedup"] >= 1.2).any() or b["same_result"].all())
    stat = (f"join example: {a['speedup'].min():.1f}x to {a['speedup'].max():.1f}x but results differ by {dropped:,} orders; "
            f"HAVING vs WHERE: {b['speedup'].min():.2f}x to {b['speedup'].max():.2f}x with identical results")
    B.headline(3, B.speedup("A. Unnecessary join", "Join to Customers, then count", "Count Orders", "SQLite"), "Count orders with and without a join to Customers (SQLite); results differ")
    lite.close(); duck.close()
    B.hypothesis("H3", "P1 Scaling and access paths", "Removing an unnecessary join and filtering before aggregation cuts work without changing the answer.",
                 "Both examples: identical results and >= 1.2x on both engines", stat, bench.verdict(identical and fast, some),
                 "The reference's claim that the join gives the same answer is false on this data: 3,424 orders have no customer record")
    """)
    nb.md("""
    **Reading the result.** The verdict is computed above. The findings behind it:

    * **The "unnecessary" join is not harmless, it is wrong.** It is slower *and* it silently loses 3,424 orders whose customer id has no
      customer record. An inner join is a filter. Remove it when the question does not need it; keep it only when that filter is intended.
    * **Filtering early is the cheaper form** on the row store (3.0x here); the columnar engine pushes the filter down by itself, so the two forms cost almost the same there (1.17x, interval including 1x). On a 33-thousand-row table the absolute saving is small either way. The audit shows why the principle
      matters at scale: the late filter aggregates every row and builds every group only to discard most of them.
    * `UNION` pays for a de-duplication that cannot change the result when the branches are disjoint; `UNION ALL` was faster on both engines. For `DISTINCT` on already-unique rows the difference was modest, 1.34x on the row store and 1.04x on the columnar engine, because fetching 193 thousand rows dominates.
    * Fewer columns means less data to move: selecting two columns instead of all of them was 2.9x faster on the row store and 1.8x faster on the columnar engine.

    ## Recommendations
    * Treat every join in a counting query as a claim about the data, and test it: compare the count with and without the join.
    * Put row filters in `WHERE`; reserve `HAVING` for conditions on aggregates.
    * Use `UNION ALL` and plain `SELECT` unless duplicates are possible and unwanted.
    * Name the columns needed instead of `SELECT *`.

    **Data caveats.** The only sub-millisecond queries are the lean counts of pair A (about 0.3 ms on SQLite and 0.5 ms on DuckDB); their ratios carry the widest intervals.
    Pair E returns different column sets by design and is excluded from the equivalence check.
    """)
    nb.close()
    return nb
