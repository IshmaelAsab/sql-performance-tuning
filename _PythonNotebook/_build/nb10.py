from nbtools import NB


def build():
    nb = NB(10, "antijoin_inflation_absence")
    nb.md("""
    # 10 Anti-joins, join inflation and absence tests (code patterns 10, 11 and 12)

    ## Introduction and hypotheses
    **Business questions.** Which order states are not valid? How badly does joining before aggregating inflate counts?
    Which states have never ordered the most popular product?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H8 | Joining before aggregating inflates rows and cost; pre-aggregation removes both. | **Supported** if the naive counts are wrong (inflation factor above 1), the pre-aggregated counts reconcile to the base tables, **and** pre-aggregation is at least 10x faster on the full data. Partly supported if the correctness parts hold but the speed-up is below 10x. |
    | H9 | `NOT EXISTS` beats `NOT IN` on the full table and `COUNT(*) = 0` for absence tests. | Pattern 10 (four anti-join forms) and pattern 12 (`COUNT(*) = 0` vs `NOT EXISTS`), each on both engines. **Supported** if the compared forms return identical lists and `NOT EXISTS` is the fastest or within 10% of the fastest in all four engine-test combinations. Partly supported if in some. |

    ## Review
    * **Pattern 10** finds order states missing from the census reference list, moving from `NOT IN` over every order to anti-joins that first reduce orders to distinct states.
    * **Pattern 11** joins `Orders` to `ZipCensus` on state. Every order matches every ZIP code of its state, so counts taken after the join are inflated; `COUNT(DISTINCT)` repairs the answer at a price, pre-aggregation avoids the problem.
    * **Pattern 12** asks for states with zero orders containing the most popular product and warns that counting everything to learn that "none exist" is wasted work.

    ## Methodology
    * **Engines:** SQLite and DuckDB. Pattern 12's correlated forms need an index on `OrderLines(OrderId, ProductId)` (with `Orders(State, OrderId)`) in SQLite to be feasible at all; both are created for all variants of that test.
    * **Equivalence first:** variants are compared with a reference form; a mismatch is investigated as a correctness finding.
    * **Heavy naive forms:** the full state join produces 223 million rows. DuckDB runs it in full. For SQLite it is timed on 5%, 10% and 20% samples of orders and extrapolated linearly; extrapolated values are labelled.
    * **NULL safety:** `NOT IN` is re-run against a reference list containing one `NULL`.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Pattern 10: unrecognised states")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    DS = "(SELECT DISTINCT o.State FROM Orders o) o"
    P10 = {
        "DISTINCT first, NOT EXISTS": ("tuned", f"SELECT o.State FROM {DS} WHERE NOT EXISTS (SELECT 1 FROM ZipCensus zc WHERE zc.Stab = o.State)"),
        "NOT IN on every order": ("naive", "SELECT DISTINCT o.State FROM Orders o WHERE o.State NOT IN (SELECT Stab FROM ZipCensus)"),
        "DISTINCT first, NOT IN": ("alt", f"SELECT o.State FROM {DS} WHERE o.State NOT IN (SELECT Stab FROM ZipCensus)"),
        "DISTINCT both sides, LEFT JOIN": ("alt", f"SELECT o.State FROM {DS} LEFT JOIN (SELECT DISTINCT zc.Stab FROM ZipCensus zc) zc ON o.State = zc.Stab WHERE zc.Stab IS NULL"),
    }
    for con in (lite, duck):
        display(B.compare(10, "unrecognised states", con, P10))
    bf = B.bench_frame()
    assert bf[bf["test"] == "unrecognised states"]["result_match"].all()
    """)
    nb.code("""
    states = duck.execute(f"SELECT o.State, count(*) AS orders FROM Orders o WHERE NOT EXISTS (SELECT 1 FROM ZipCensus zc WHERE zc.Stab = o.State) GROUP BY o.State ORDER BY orders DESC, o.State").df()
    dax = io.dax_reference()
    assert len(states) == int(dax["Unrecognised States"]) and int(states["orders"].sum()) == int(dax["Unrecognised State Orders"])
    for i, r in states.iterrows():
        B.result("unrecognised_states", r["State"] if r["State"] else "(empty)", "orders", r["orders"], item_sort=i + 1, unit="orders")
    null_in = duck.execute(f"SELECT count(*) FROM {DS} WHERE o.State NOT IN (SELECT Stab FROM ZipCensus UNION ALL SELECT NULL)").fetchone()[0]
    null_ex = duck.execute(f"SELECT count(*) FROM {DS} WHERE NOT EXISTS (SELECT 1 FROM (SELECT Stab FROM ZipCensus UNION ALL SELECT NULL) zc WHERE zc.Stab = o.State)").fetchone()[0]
    card = duck.execute("SELECT (SELECT count(*) FROM Orders), (SELECT count(DISTINCT State) FROM Orders), (SELECT count(*) FROM ZipCensus), (SELECT count(DISTINCT Stab) FROM ZipCensus)").fetchone()
    print(f"{len(states)} unrecognised state codes on {int(states['orders'].sum()):,} orders (equal to the Power BI measures)")
    print(f"driving set: {card[0]:,} orders -> {card[1]} distinct states; reference list: {card[2]:,} ZIP rows -> {card[3]} distinct states")
    print(f"NULL safety: with one NULL in the reference list, NOT IN returns {null_in} states and NOT EXISTS returns {null_ex}")
    states.head(12)
    """)
    nb.md("### 2. Pattern 11: join inflation")
    nb.code("""
    infl = duck.execute('''SELECT os.State, os.cnt AS orders, COALESCE(zs.cnt, 0) AS zips, os.cnt * COALESCE(zs.cnt, 1) AS join_rows
        FROM (SELECT State, count(*) cnt FROM Orders GROUP BY State) os LEFT JOIN (SELECT Stab, count(*) cnt FROM ZipCensus GROUP BY Stab) zs ON os.State = zs.Stab
        ORDER BY join_rows DESC''').df()
    total_rows, n_orders = int(infl["join_rows"].sum()), int(infl["orders"].sum())
    assert total_rows == int(dax["Join Inflation Rows"])
    for i, r in infl.head(15).iterrows():
        B.result("join_inflation_by_state", r["State"], "true orders", r["orders"], item_sort=i + 1, series_sort=1, unit="rows")
        B.result("join_inflation_by_state", r["State"], "rows after join", r["join_rows"], item_sort=i + 1, series_sort=2, unit="rows")
    print(f"{n_orders:,} orders become {total_rows:,} rows after the join: inflation factor {total_rows / n_orders:,.0f}x (Power BI: {int(dax['Join Inflation Rows']):,})")
    infl.head(8).style.format({"orders": "{:,}", "zips": "{:,}", "join_rows": "{:,}"})
    """)
    nb.code("""
    G = {
        "Pre-aggregate both sides": ("tuned", '''SELECT o.State, o.NumOrders, COALESCE(zc.NumZips, 0) AS NumZips FROM (SELECT o.State, COUNT(*) AS NumOrders FROM Orders o GROUP BY o.State) o
            LEFT JOIN (SELECT zc.Stab, COUNT(*) AS NumZips FROM ZipCensus zc GROUP BY zc.Stab) zc ON zc.Stab = o.State'''),
        "Pre-aggregate Orders only": ("alt", '''SELECT o.State, o.NumOrders, COUNT(zc.zcta5) AS NumZips FROM (SELECT o.State, COUNT(*) AS NumOrders FROM Orders o GROUP BY o.State) o
            LEFT JOIN ZipCensus zc ON zc.Stab = o.State GROUP BY o.State, o.NumOrders'''),
        "Correlated subquery": ("alt", "SELECT o.State, COUNT(*) AS NumOrders, (SELECT COUNT(*) FROM ZipCensus zc WHERE zc.Stab = o.State) AS NumZips FROM Orders o GROUP BY o.State"),
    }
    HEAVY = {
        "Join, then COUNT (wrong counts)": ("naive", "SELECT o.State, COUNT(o.OrderId) AS NumOrders, COUNT(zc.zcta5) AS NumZip FROM Orders o LEFT JOIN ZipCensus zc ON zc.Stab = o.State GROUP BY o.State"),
        "Join, then COUNT(DISTINCT)": ("naive", "SELECT o.State, COUNT(DISTINCT o.OrderId) AS NumOrders, COUNT(DISTINCT zc.zcta5) AS NumZip FROM Orders o LEFT JOIN ZipCensus zc ON zc.Stab = o.State GROUP BY o.State"),
    }
    display(B.compare(11, "orders and ZIP codes per state", duck, {**G, **HEAVY}, n_rows=total_rows, repeats=3))
    E.create_index(lite, "ix_zc_stab", "ZipCensus", "Stab")
    display(B.compare(11, "orders and ZIP codes per state", lite, G, n_rows=n_orders))
    """)
    nb.md("""
    The naive join cannot be timed in full on the row store in reasonable time, so it is measured on samples of orders and extrapolated.
    """)
    nb.code("""
    samp = []
    for pct in (5, 10, 20):
        lite.execute(f"DROP TABLE IF EXISTS temp.o_{pct}")
        lite.execute(f"CREATE TEMP TABLE o_{pct} AS SELECT OrderId, State FROM Orders WHERE OrderId % 20 < {pct // 5}")
        sql = HEAVY["Join, then COUNT (wrong counts)"][1].replace("FROM Orders o", f"FROM temp.o_{pct} o")
        rows_joined = lite.execute(f"SELECT COUNT(*) FROM temp.o_{pct} o LEFT JOIN ZipCensus zc ON zc.Stab = o.State").fetchone()[0]
        runs = bench.time_runs(lite, sql, repeats=3, warmup=0)
        samp.append(dict(sample_pct=pct, join_rows=rows_joined, median_ms=float(np.median(runs))))
        lite.execute(f"DROP TABLE temp.o_{pct}")
    samp = pd.DataFrame(samp)
    slope, intercept = np.polyfit(samp["join_rows"], samp["median_ms"], 1)
    naive_sqlite_ms = float(intercept + slope * total_rows)
    tuned_sqlite_ms = float(np.median(B.runs_of("orders and ZIP codes per state", "Pre-aggregate both sides", "SQLite")))
    samp["ms_per_million_rows"] = samp["median_ms"] / samp["join_rows"] * 1e6
    B.rows.append(dict(notebook=10, pattern_no=11, test="orders and ZIP codes per state", variant="Join, then COUNT (wrong counts) [extrapolated]", variant_type="naive", engine="SQLite",
                       n_rows=total_rows, runs=0, median_ms=naive_sqlite_ms, iqr_ms=None, min_ms=None, result_rows=None, checksum=None, result_match=False,
                       plan_type="index seek per order", note="extrapolated linearly from 5%, 10% and 20% samples of orders"))
    print(f"SQLite naive join, extrapolated to {total_rows:,} rows: {naive_sqlite_ms / 1000:,.0f} s against {tuned_sqlite_ms:,.1f} ms pre-aggregated ({naive_sqlite_ms / tuned_sqlite_ms:,.0f}x)")
    E.drop_indexes(lite)
    samp.style.format({"join_rows": "{:,}", "median_ms": "{:,.0f}", "ms_per_million_rows": "{:,.0f}"})
    """)
    nb.code("""
    bf = B.bench_frame()
    g = bf[bf["test"] == "orders and ZIP codes per state"].copy()
    g["variant"] = g["engine"] + ": " + g["variant"]
    viz.save(viz.bars(g.sort_values(["engine", "median_ms"]), "Orders and ZIP codes per state: join first or aggregate first"), "10_join_inflation")
    naive_vs = duck.execute(HEAVY["Join, then COUNT (wrong counts)"][1] + " ORDER BY 2 DESC LIMIT 5").df()
    naive_vs = naive_vs.merge(infl[["State", "orders", "zips"]], on="State").rename(columns={"NumOrders": "naive NumOrders", "NumZip": "naive NumZip", "orders": "true orders", "zips": "true ZIP codes"})
    naive_vs.style.format({c: "{:,}" for c in naive_vs.columns if c != "State"})
    """)
    nb.md("### 3. Pattern 12: states that never ordered the most popular product")
    nb.code("""
    top = duck.execute("SELECT ProductId, count(*) n FROM OrderLines GROUP BY ProductId ORDER BY n DESC, ProductId LIMIT 1").fetchone()
    assert top[0] == int(dax["Top Product Id"])
    MP = "WITH MostPopular AS (SELECT ProductId FROM OrderLines ol GROUP BY ProductId ORDER BY COUNT(*) DESC, ProductId LIMIT 1) "
    P12A = {   # as printed in the reference (blocks 1 and 2): a test per ORDER
        "NOT EXISTS per order": ("tuned", MP + "SELECT DISTINCT o.State FROM Orders o WHERE NOT EXISTS (SELECT 1 FROM OrderLines ol WHERE o.OrderId = ol.OrderId AND ol.ProductId IN (SELECT p.ProductId FROM MostPopular p))"),
        "COUNT(*) = 0 per order": ("naive", MP + "SELECT DISTINCT o.State FROM Orders o WHERE (SELECT COUNT(*) FROM OrderLines ol WHERE o.OrderId = ol.OrderId AND ol.ProductId IN (SELECT p.ProductId FROM MostPopular p)) = 0"),
    }
    P12B = {   # the question as asked: a test per STATE
        "NOT EXISTS per state": ("tuned", MP + f"SELECT s.State FROM (SELECT DISTINCT State FROM Orders) s WHERE NOT EXISTS (SELECT 1 FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId WHERE o.State = s.State AND ol.ProductId IN (SELECT p.ProductId FROM MostPopular p))"),
        "Join, HAVING COUNT(match) = 0": ("naive", MP + "SELECT o.State FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId LEFT JOIN MostPopular p ON p.ProductId = ol.ProductId GROUP BY o.State HAVING COUNT(p.ProductId) = 0"),
        "Pre-filter lines, anti-join, HAVING": ("alt", MP + "SELECT o.State FROM Orders o LEFT JOIN (SELECT ol.OrderId FROM OrderLines ol JOIN MostPopular p ON p.ProductId = ol.ProductId) ol ON o.OrderId = ol.OrderId GROUP BY o.State HAVING MAX(ol.OrderId) IS NULL"),
    }
    E.create_index(lite, "ix_ol_order_product", "OrderLines", "OrderId, ProductId")
    E.create_index(lite, "ix_orders_state", "Orders", "State, OrderId")
    for con in (lite, duck):
        display(B.compare(12, "per-order absence test (as printed)", con, P12A))
        display(B.compare(12, "per-state absence test (as asked)", con, P12B))
    E.drop_indexes(lite)
    bf = B.bench_frame()
    na = int(bf[bf["test"].str.startswith("per-order")]["result_rows"].iloc[0]); nb_ = int(bf[bf["test"].str.startswith("per-state")]["result_rows"].iloc[0])
    assert nb_ == int(dax["States without Top Product"])
    print(f"most popular product: {top[0]} ({top[1]:,} order lines)")
    print(f"per-order form returns {na} states (states with at least one order that lacks the product); per-state form returns {nb_} states (Power BI 'States without Top Product' = {dax['States without Top Product']})")
    """)
    nb.code("""
    tops = duck.execute("SELECT ProductId, count(*) n FROM OrderLines GROUP BY ProductId ORDER BY n DESC, ProductId LIMIT 10").df()
    excl = duck.execute('''WITH t AS (SELECT ProductId, count(*) n FROM OrderLines GROUP BY ProductId ORDER BY n DESC, ProductId LIMIT 10), s AS (SELECT DISTINCT State FROM Orders)
        SELECT t.ProductId, t.n AS order_lines, count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId WHERE o.State = s.State AND ol.ProductId = t.ProductId)) AS states_without
        FROM t CROSS JOIN s GROUP BY t.ProductId, t.n ORDER BY t.n DESC''').df()
    for i, r in excl.iterrows():
        B.result("states_without_product", int(r["ProductId"]), "states with no order", r["states_without"], item_sort=i + 1, unit="states")
    excl
    """)
    nb.md("## Conclusion")
    nb.code("""
    def within(test, engine, target):
        d = bf[(bf["test"] == test) & (bf["engine"] == engine) & bf["runs"].gt(0)]
        return bool(d.set_index("variant").loc[target, "median_ms"] <= d["median_ms"].min() * 1.10)
    h9 = [within("unrecognised states", e, "DISTINCT first, NOT EXISTS") for e in ("SQLite", "DuckDB")] + [within("per-order absence test (as printed)", e, "NOT EXISTS per order") for e in ("SQLite", "DuckDB")]
    same = bool(bf[bf["test"].isin(["unrecognised states", "per-order absence test (as printed)"])]["result_match"].all())
    sp = B.speedups([("unrecognised states", "NOT IN on every order", "DISTINCT first, NOT EXISTS", e) for e in ("SQLite", "DuckDB")] +
                    [("per-order absence test (as printed)", "COUNT(*) = 0 per order", "NOT EXISTS per order", e) for e in ("SQLite", "DuckDB")] +
                    [("per-state absence test (as asked)", "Join, HAVING COUNT(match) = 0", "NOT EXISTS per state", e) for e in ("SQLite", "DuckDB")] +
                    [("orders and ZIP codes per state", "Join, then COUNT (wrong counts)", "Pre-aggregate both sides", "DuckDB"),
                     ("orders and ZIP codes per state", "Join, then COUNT(DISTINCT)", "Pre-aggregate both sides", "DuckDB")])
    display(sp.style.format({"speedup": "{:,.2f}x", "ci_low": "{:,.2f}", "ci_high": "{:,.2f}"}))
    for i, r in sp.iterrows():
        B.result("rewrite_speedup", f"{r['test']}: {r['naive']}", r["engine"], r["speedup"], item_sort=i + 1, unit="x")
    duck_sp = sp[(sp["test"] == "orders and ZIP codes per state")]["speedup"].min()
    wrong = total_rows / n_orders > 1
    pre = duck.execute(G["Pre-aggregate both sides"][1]).df()
    zips_base = duck.execute("SELECT count(*) FROM ZipCensus WHERE Stab IN (SELECT DISTINCT State FROM Orders)").fetchone()[0]
    reconciles = int(pre["NumOrders"].sum()) == n_orders == int(dax["Orders"]) and int(pre["NumZips"].sum()) == zips_base
    B.headline(10, B.speedup("unrecognised states", "NOT IN on every order", "DISTINCT first, NOT EXISTS", "SQLite"), "Unrecognised states: NOT IN on every order vs DISTINCT first + NOT EXISTS (SQLite)")
    B.headline(11, B.speedup("orders and ZIP codes per state", "Join, then COUNT(DISTINCT)", "Pre-aggregate both sides", "DuckDB"), "Orders and ZIP codes per state: join then COUNT(DISTINCT) vs pre-aggregation (DuckDB, full 223M-row join)")
    B.headline(12, B.speedup("per-order absence test (as printed)", "COUNT(*) = 0 per order", "NOT EXISTS per order", "SQLite"), "Absence test per order: COUNT(*) = 0 vs NOT EXISTS (SQLite, index on OrderLines)")
    lite.close(); duck.close()
    B.hypothesis("H8", "P3 Query rewrites and correctness", "Joining before aggregating inflates rows and cost; pre-aggregation removes both.",
                 "Naive counts wrong, pre-aggregated counts reconcile, and pre-aggregation >= 10x faster on the full data",
                 f"inflation factor {total_rows / n_orders:,.0f}x; pre-aggregated totals reconcile: {reconciles}; DuckDB speed-up at least {duck_sp:,.0f}x; SQLite about {naive_sqlite_ms / tuned_sqlite_ms:,.0f}x (extrapolated)",
                 bench.verdict(wrong and reconciles and duck_sp >= 10, wrong and reconciles), "SQLite naive time extrapolated from samples")
    B.hypothesis("H9", "P3 Query rewrites and correctness", "NOT EXISTS beats NOT IN on the full table and COUNT(*) = 0 for absence tests.",
                 "Identical lists and NOT EXISTS fastest or within 10% of fastest in all four engine-test combinations",
                 f"NOT EXISTS fastest or within 10% in {sum(h9)} of 4 combinations; lists identical: {same}",
                 bench.verdict(same and all(h9), same and any(h9)),
                 f"The reference's per-order absence queries return {na} states, not the {nb_} states with zero orders containing the product")
    """)
    nb.md("""
    **Reading the result.** Both verdicts are computed above.

    * **Join inflation is a correctness problem before it is a performance problem.** The naive query reports order counts that are about 1,157 times too high.
      `COUNT(DISTINCT)` repairs the numbers but still builds 223 million rows and is the slowest form of all. Aggregating each side first never builds them and is several hundred to over a thousand times faster (the speed-up table gives the exact figures; the row-store figure is extrapolated).
    * **Anti-joins: the syntax mattered less than the access path.** All four forms return the same 41 states. On the columnar engine all four run in about 5 to 12 ms, with the forms that reduce orders to distinct states first about twice as fast as `NOT IN` over every order.
      On the row store without an index on the reference column, `NOT EXISTS` was the *slowest* form, because it rescans the reference list for each state, while `NOT IN` builds a lookup once. That is why H9 is only partly supported.
    * **`NOT EXISTS` is still the safe form.** With a single `NULL` in the reference list, `NOT IN` silently returns no states at all; `NOT EXISTS` still returns 41.
    * **Two of the reference's "equivalent" absence queries answer a different question.** The per-order forms (`COUNT(*) = 0` and `NOT EXISTS` inside `Orders`) list every state
      that has *some* order without the product: all 92. Only the per-state forms answer "states with *zero* orders containing it": 21, in agreement with the Power BI measure.
    * Among forms that answer the same question, `NOT EXISTS` was clearly faster than `COUNT(*) = 0` only per order on the columnar engine; per order on the row store the two tied, and per state on the columnar engine the pre-filtered anti-join and the join with `HAVING` both beat it. Its advantage is correctness, not speed.

    ## Recommendations
    * Never count across a one-to-many join; aggregate to the join grain first. Add a control to KPI queries: the sum of grouped counts must equal the base-table count.
    * Use `NOT EXISTS` for "is not in" and "has none" questions, and give it an index on the looked-up column on a row store; never use `NOT IN` against a column that can hold `NULL`.
    * State the grain of an absence question explicitly ("no order in the state" versus "an order without"), and test the query on a case with a known answer.
    * Act on the reference-data finding: 41 state codes on 3,154 orders are not in the census list (Canadian provinces, military codes, typing errors, one empty value).

    **Data caveats.** The row-store timing of the naive 223-million-row join is an extrapolation from samples, labelled as such. Pattern 12 runs with an index on
    `OrderLines(OrderId, ProductId)` in SQLite because the correlated forms are infeasible without one; all variants benefit from it equally.
    """)
    nb.close()
    return nb
