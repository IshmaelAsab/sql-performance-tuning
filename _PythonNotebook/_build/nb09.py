from nbtools import NB


def build():
    nb = NB(9, "or_rewrites")
    nb.md("""
    # 09 Rewriting OR conditions (code pattern 9)

    ## Introduction and hypotheses
    **Business question.** When is `OR` harmless, and when should it be rewritten as `UNION ALL`, separate joins or separate subqueries?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H7 | Multi-column `OR` conditions are slower than `UNION ALL` or split-join rewrites. | Four multi-column `OR` cases on SQLite with supporting indexes in place. **Supported** if every rewrite returns the same rows and is at least 2x faster. Partly supported if at least one rewrite is 2x faster with the same rows. Rejected otherwise. |

    ## Review
    Pattern 9 moves from an `OR` on one column (usually fine), through an `OR` of two-column conditions, the same across a join, an `OR`
    inside a join predicate (order lines shipped *or* billed on a national holiday), to an `OR` of two different columns inside a subquery
    (ZIP codes with high household *or* family income). The suggested rewrites give each branch its own access path.

    ## Methodology
    * **Engines:** SQLite with indexes on every column the branches filter or join on; DuckDB without indexes as the columnar comparison.
    * **Equivalence first.** `UNION ALL` does not remove duplicates, so a rewrite is only valid if no row satisfies two branches; this is tested for each case.
    * The business figures behind the cases are reconciled to the Power BI measures.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. The cases")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    for n_, t_, c_ in [("ix_or_state_city", "Orders", "State, City"), ("ix_or_orders_id", "Orders", "OrderId"), ("ix_or_orders_zip", "Orders", "ZipCode"),
                       ("ix_or_ol_order", "OrderLines", "OrderId"), ("ix_or_ol_ship", "OrderLines", "ShipDate"), ("ix_or_ol_bill", "OrderLines", "BillDate"),
                       ("ix_or_cal_date", "Calendar", "Date"), ("ix_or_zc_hh", "ZipCensus", "MedianHHInc"), ("ix_or_zc_fam", "ZipCensus", "MedianFamInc")]:
        E.create_index(lite, n_, t_, c_)
    BM = "((o.State = 'MA' AND o.City = 'BOSTON') OR (o.State = 'FL' AND o.City = 'MIAMI'))"
    CASES = {
        "O1 same-column OR": {
            "OR": ("naive", "SELECT o.* FROM Orders o WHERE State = 'MA' OR State = 'NY'"),
            "IN list": ("alt", "SELECT o.* FROM Orders o WHERE State IN ('MA', 'NY')"),
            "UNION ALL": ("tuned", "SELECT o.* FROM Orders o WHERE State = 'MA' UNION ALL SELECT o.* FROM Orders o WHERE State = 'NY'")},
        "O2 two-column OR": {
            "OR": ("naive", f"SELECT o.* FROM Orders o WHERE {BM}"),
            "UNION ALL": ("tuned", "SELECT o.* FROM Orders o WHERE o.State = 'MA' AND o.City = 'BOSTON' UNION ALL SELECT o.* FROM Orders o WHERE o.State = 'FL' AND o.City = 'MIAMI'")},
        "O3 two-column OR across a join": {
            "OR": ("naive", f"SELECT ol.* FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId WHERE {BM} AND ol.TotalPrice > 0"),
            "UNION ALL": ("tuned", "SELECT ol.* FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId WHERE o.State = 'MA' AND o.City = 'BOSTON' AND ol.TotalPrice > 0 "
                                   "UNION ALL SELECT ol.* FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId WHERE o.State = 'FL' AND o.City = 'MIAMI' AND ol.TotalPrice > 0")},
        "O4 OR inside the join predicate": {
            "OR in ON clause": ("naive", "SELECT c.hol_National, ol.* FROM OrderLines ol JOIN Calendar c ON (ol.ShipDate = c.Date OR ol.BillDate = c.Date) AND c.hol_National <> ''"),
            "Two LEFT JOINs": ("tuned", "SELECT COALESCE(cs.hol_National, cb.hol_National) AS hol_National, ol.* FROM OrderLines ol "
                                        "LEFT JOIN Calendar cs ON ol.ShipDate = cs.Date AND cs.hol_National <> '' LEFT JOIN Calendar cb ON ol.BillDate = cb.Date AND cb.hol_National <> '' "
                                        "WHERE cs.Date IS NOT NULL OR cb.Date IS NOT NULL")},
        "O5 OR of two columns in a subquery": {
            "One subquery with OR": ("naive", "SELECT o.* FROM Orders o WHERE o.ZipCode IN (SELECT zcta5 FROM ZipCensus zc WHERE MedianHHInc > 250000 OR MedianFamInc > 250000)"),
            "Two subqueries": ("tuned", "SELECT * FROM Orders o WHERE o.ZipCode IN (SELECT zcta5 FROM ZipCensus WHERE MedianHHInc > 250000) OR o.ZipCode IN (SELECT zcta5 FROM ZipCensus WHERE MedianFamInc > 250000)")},
    }
    for test, variants in CASES.items():
        for con in (lite, duck):
            B.compare(9, test, con, variants)
    bf = B.bench_frame()
    bf[["test", "engine", "variant", "variant_type", "median_ms", "iqr_ms", "result_rows", "result_match", "plan_type"]]
    """)
    nb.md("""
    ### 2. Are the rewrites really equivalent?
    A `UNION ALL` rewrite double-counts any row that satisfies both branches. The join case needs a closer look: the `OR` join returns one row per
    matching calendar day, the two-join form one row per order line.
    """)
    nb.code("""
    dup = pd.DataFrame([
        ("O1", "orders with State = 'MA' and State = 'NY'", duck.execute("SELECT count(*) FROM Orders WHERE State = 'MA' AND State = 'NY'").fetchone()[0]),
        ("O2/O3", "orders in Boston MA and in Miami FL", duck.execute("SELECT count(*) FROM Orders o WHERE (o.State = 'MA' AND o.City = 'BOSTON') AND (o.State = 'FL' AND o.City = 'MIAMI')").fetchone()[0]),
        ("O4", "lines shipped on one national holiday and billed on a different one", duck.execute(
            "SELECT count(*) FROM OrderLines ol JOIN Calendar cs ON ol.ShipDate = cs.Date AND cs.hol_National <> '' JOIN Calendar cb ON ol.BillDate = cb.Date AND cb.hol_National <> '' WHERE ol.ShipDate <> ol.BillDate").fetchone()[0]),
        ("O5", "ZIP codes above the threshold on both incomes", duck.execute("SELECT count(*) FROM ZipCensus WHERE MedianHHInc > 250000 AND MedianFamInc > 250000").fetchone()[0])],
        columns=["case", "rows satisfying both branches", "count"])
    o4 = bf[(bf["test"].str.startswith("O4")) & (bf["engine"] == "DuckDB")].set_index("variant")["result_rows"]
    lines_distinct = duck.execute("SELECT count(*) FROM OrderLines ol WHERE ShipDate IN (SELECT Date FROM Calendar WHERE hol_National <> '') OR BillDate IN (SELECT Date FROM Calendar WHERE hol_National <> '')").fetchone()[0]
    dax = io.dax_reference()
    assert lines_distinct == int(dax["Holiday Ship-or-Bill Lines"])
    assert bf[bf["test"].str.startswith("O3")]["result_rows"].iloc[0] == int(dax["Paid Lines Boston or Miami"])
    assert bf[bf["test"].str.startswith("O5")]["result_rows"].iloc[0] == int(dax["High-Income ZIP Orders"])
    assert bf[bf["test"].str.startswith("O1")]["result_rows"].iloc[0] == int(dax["Orders MA or NY"])
    print(f"O4: the OR join returns {o4['OR in ON clause']:,} rows, the two-join form {o4['Two LEFT JOINs']:,}; distinct order lines on a holiday = {lines_distinct:,} (Power BI: {dax['Holiday Ship-or-Bill Lines']})")
    dup
    """)
    nb.md("### 3. Speed-ups")
    nb.code("""
    spec = []
    for test, variants in CASES.items():
        naive = next(k for k, v in variants.items() if v[0] == "naive"); tuned = next(k for k, v in variants.items() if v[0] == "tuned")
        spec += [(test, naive, tuned, e) for e in ("SQLite", "DuckDB")]
    sp = B.speedups(spec)
    sp["same_rows"] = [bool(bf[(bf["test"] == t) & (bf["engine"] == e) & (bf["variant"] == v)]["result_match"].iloc[0]) for t, v, e in zip(sp["test"], sp["tuned"], sp["engine"])]
    plan_ = bf[bf["engine"] == "SQLite"].set_index(["test", "variant"])["plan_type"]
    sp["naive_plan"] = [plan_.get((t, v), "") if e == "SQLite" else "columnar" for t, v, e in zip(sp["test"], sp["naive"], sp["engine"])]
    for i, r in sp.iterrows():
        B.result("or_rewrite_speedup", r["test"], r["engine"], r["speedup"], item_sort=int(r["test"][1]), series_sort=1 if r["engine"] == "SQLite" else 2, unit="x")
    for e, name in (("SQLite", "09_or_rewrites_sqlite"), ("DuckDB", "09_or_rewrites_duckdb")):
        viz.save(viz.bars(bf[bf["engine"] == e].assign(variant=lambda d: d["test"].str[:2] + " " + d["variant"]), f"{e}: OR forms and their rewrites" + (" (indexes on every filtered column)" if e == "SQLite" else " (no indexes)")), name)
    sp.style.format({"speedup": "{:.2f}x", "ci_low": "{:.2f}", "ci_high": "{:.2f}"})
    """)
    nb.md("## Conclusion")
    nb.code("""
    multi = sp[(sp["engine"] == "SQLite") & ~sp["test"].str.startswith("O1")]
    good = multi[(multi["speedup"] >= 2) & multi["same_rows"]]
    stat = "SQLite, indexes in place: " + "; ".join(f"{r.test[:2]} {r.speedup:.2f}x" + ("" if r.same_rows else " (different rows)") for r in multi.itertuples())
    o1 = sp[(sp["engine"] == "SQLite") & sp["test"].str.startswith("O1")]["speedup"].iloc[0]
    B.headline(9, B.speedup("O3 two-column OR across a join", "OR", "UNION ALL", "SQLite"), "Two-column OR across a join vs UNION ALL (SQLite, indexes in place)")
    E.drop_indexes(lite); lite.close(); duck.close()
    B.hypothesis("H7", "P3 Query rewrites and correctness", "Multi-column OR conditions are slower than UNION ALL or split-join rewrites.",
                 "Four multi-column OR cases on SQLite with indexes: every rewrite same rows and >= 2x faster", stat,
                 bench.verdict(len(good) == len(multi), len(good) > 0),
                 f"Same-column OR vs UNION ALL: {o1:.2f}x; rewrites at least 2x faster with identical rows: {len(good)} of {len(multi)}")
    """)
    nb.md("""
    **Reading the result.** The verdict is computed above; the table of speed-ups shows where it comes from.

    * **On the row store, with indexes in place, no rewrite was materially faster.** SQLite splits most `OR` conditions (O2, O3, O5) into separate index searches by itself, so the hand-written `UNION ALL`, split joins and split subqueries
      run in about the same time as the `OR` form. The hypothesis is rejected for this engine.
    * **On the columnar engine the picture is mixed.** The `OR` inside a join predicate is the one case where a rewrite pays off clearly: two equality joins can use hash joins, the `OR` join cannot, and the rewrite is
      about 12 times faster. The `UNION ALL` rewrites, in contrast, are *slower* there, because each branch scans the table again.
    * **`OR` on one column is harmless** on both engines; it behaves like an `IN` list.
    * **Rewrites are not automatically equivalent.** `UNION ALL` double-counts any row that satisfies two branches, and an `OR` join returns one row per matching calendar day where the two-join form returns one per order line.
      On this data no row satisfies two branches in O1 to O4. In O5 ten ZIP codes meet both income thresholds, but its rewrite keeps two `IN` subqueries joined by `OR` rather than `UNION ALL`, so it still returns the same 1,054 orders. The duplicate-risk table is the test that must pass before a rewrite is trusted.

    ## Recommendations
    * Do not rewrite `OR` by habit. Look at the plan first; rewrite only where it shows a scan or a nested-loop join that the rewrite would avoid, and measure.
    * Prefer two equality joins to one join with `OR` in its condition on engines that rely on hash joins.
    * Before any `UNION ALL` rewrite, run the duplicate-risk query (rows satisfying more than one branch must be zero).

    **Data caveats.** SQLite applies its own OR-to-index-union optimisation; engines without it would show larger gains from the rewrites, engines with a
    stronger one smaller gains. High-income ZIP codes are rare (1,054 orders), so case O5 is a small-result case.
    """)
    nb.close()
    return nb
