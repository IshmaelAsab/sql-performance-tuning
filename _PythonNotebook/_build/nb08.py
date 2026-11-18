from nbtools import NB


def build():
    nb = NB(8, "composite_indexes_joins")
    nb.md("""
    # 08 Composite indexes on one table and across joins (code patterns 7 and 8)

    ## Introduction and hypotheses
    **Business questions.** Which index design fits which query? And, from the same pattern, do subscriber stop rates differ by market?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H6 | Composite index column order matters once a range, grouping or sort is involved. | Three queries with an equality on `TotalPrice` and a range, group or sort on `NumUnits`. **Supported** if the equality-first index `(TotalPrice, NumUnits)` is at least 2x faster than the reversed index `(NumUnits, TotalPrice)` on all three. Partly supported if on some. |
    | H12 | Stop rates differ by market for a single start cohort. | Stop rate with 95% confidence interval by market for subscribers who started on 26 Dec 2005. **Supported** if at least one pair of intervals does not overlap and its rates differ by at least 2 percentage points. |

    ## Review
    Pattern 7 walks through seven single-table queries on `OrderLines(TotalPrice, NumUnits)`: two equalities, an equality plus a range,
    grouping, and sorting. Its eighth query computes a stop rate with a confidence interval by market for one start date on the
    5-million-row `Subscribers` table, and argues for an index starting with `StartDate`, then `Market`.
    Pattern 8 extends the idea to joins: the table carrying the filter should drive the join, and multi-table queries need a portfolio of indexes.

    ## Methodology
    * **Engine:** SQLite. For each index design, all other benchmark indexes are dropped, the design is created, statistics are refreshed, and the query is run as written (the optimiser chooses).
    * **Designs on OrderLines:** none; single `(TotalPrice)`; composite `(TotalPrice, NumUnits)`; reversed `(NumUnits, TotalPrice)`.
    * **Designs on Subscribers:** none; `(Market, StartDate)`; `(StartDate, Market)`; covering `(StartDate, Market, StopType)`.
    * **H12 statistics:** normal-approximation interval as in the reference SQL, Wilson interval as a check, pairwise two-proportion z-tests with Holm adjustment, Cohen's *h* as effect size. Stop counts are reconciled to the Power BI measures.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Seven queries, four index designs (pattern 7)")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    Q = {
        "Q1 equality + equality": "SELECT * FROM OrderLines WHERE TotalPrice = 0 AND NumUnits = 2",
        "Q2 equality + range": "SELECT * FROM OrderLines WHERE TotalPrice = 0 AND NumUnits >= 2",
        "Q3 group by price": "SELECT TotalPrice, COUNT(*) FROM OrderLines GROUP BY TotalPrice",
        "Q4 equality, group by units": "SELECT NumUnits, COUNT(*) FROM OrderLines WHERE TotalPrice = 0 GROUP BY NumUnits",
        "Q5 range, group by units": "SELECT NumUnits, COUNT(*) FROM OrderLines WHERE TotalPrice > 0 GROUP BY NumUnits",
        "Q6 equality, sort by units": "SELECT * FROM OrderLines WHERE TotalPrice = 0 ORDER BY NumUnits DESC LIMIT 1000",
        "Q7 range, sort by units": "SELECT * FROM OrderLines WHERE TotalPrice > 0 ORDER BY NumUnits DESC LIMIT 1000",
    }
    DESIGNS = {"No index": None, "(TotalPrice)": "TotalPrice", "(TotalPrice, NumUnits)": "TotalPrice, NumUnits", "(NumUnits, TotalPrice)": "NumUnits, TotalPrice"}
    sig = {}
    for design, cols in DESIGNS.items():
        E.drop_indexes(lite)
        if cols:
            E.create_index(lite, "ix_ol_design", "OrderLines", cols)
        for name, sql in Q.items():
            B.compare(7, name, lite, {design: ("naive" if cols is None else "alt", sql)}, check=True)
            sig.setdefault(name, set()).add(B.rows[-1]["checksum"] if "LIMIT" not in sql else B.rows[-1]["result_rows"])
    assert all(len(v) == 1 for v in sig.values()), "an index design changed a result"
    E.drop_indexes(lite)
    bf = B.bench_frame()
    m = bf[bf["pattern_no"] == 7].pivot(index="test", columns="variant", values="median_ms")[list(DESIGNS)]
    plans = bf[bf["pattern_no"] == 7].pivot(index="test", columns="variant", values="plan_type")[list(DESIGNS)]
    for i, (q, r) in enumerate(m.iterrows()):
        for j, dname in enumerate(DESIGNS):
            B.result("index_design_matrix", q, dname, r[dname], item_sort=i + 1, series_sort=j + 1, unit="ms")
    viz.save(viz.heat(m.to_numpy(), list(m.index), list(m.columns), "Median runtime of seven queries under four index designs (dark = fast)"), "08_index_design_matrix")
    plans
    """)
    nb.md("""
    Queries 6 and 7 are limited to the first 1,000 rows so that the sort, not the transfer of 240 thousand rows, is what is measured.
    """)
    nb.code("""
    rel = (m.div(m.min(axis=1), axis=0)).round(1)
    best = m.idxmin(axis=1).rename("fastest design")
    order_ratio = (m["(NumUnits, TotalPrice)"] / m["(TotalPrice, NumUnits)"]).rename("reversed / equality-first")
    pd.concat([rel.add_suffix("  (x best)"), best, order_ratio.round(1)], axis=1)
    """)
    nb.md("### 2. Stop rate by market for one start cohort: index design on 5 million rows (pattern 7, query 8)")
    nb.code("""
    STOP = '''SELECT Market, stoprate - 1.96 * stderr AS conflower, stoprate + 1.96 * stderr AS confupper, stoprate, stderr, numstarts, numstops
    FROM (SELECT Market, SQRT(stoprate * (1 - stoprate) / numstarts) AS stderr, stoprate, numstarts, numstops
          FROM (SELECT Market, COUNT(*) AS numstarts, SUM(CASE WHEN StopType IS NOT NULL THEN 1 ELSE 0 END) AS numstops,
                       AVG(CASE WHEN StopType IS NOT NULL THEN 1.0 ELSE 0 END) AS stoprate
                FROM Subscribers WHERE StartDate IN ('2005-12-26') GROUP BY Market) s) s'''
    SUBS = {"No index": None, "(Market, StartDate)": "Market, StartDate", "(StartDate, Market)": "StartDate, Market", "(StartDate, Market, StopType)": "StartDate, Market, StopType"}
    for design, cols in SUBS.items():
        E.drop_indexes(lite)
        if cols:
            E.create_index(lite, "ix_sub_design", "Subscribers", cols)
        B.compare(7, "Q8 stop rate by market", lite, {design: ("naive" if cols is None else ("tuned" if design.startswith("(StartDate") else "alt"), STOP)}, n_rows=5068035)
    E.drop_indexes(lite)
    B.compare(7, "Q8 stop rate by market", duck, {"Columnar scan (no index)": ("alt", STOP)}, n_rows=5068035)
    q8 = B.bench_frame().query("test == 'Q8 stop rate by market'")
    assert q8["checksum"].nunique() == 1
    viz.save(viz.bars(q8.assign(variant=lambda d: d["engine"] + ": " + d["variant"]), "Stop rate for one start date out of 5 million subscribers"), "08_stop_rate_index_designs")
    q8[["engine", "variant", "median_ms", "iqr_ms", "plan_type"]]
    """)
    nb.md("### 3. H12: do stop rates differ by market?")
    nb.code("""
    sr = duck.execute(STOP + " ORDER BY Market").df()
    sr["wilson_low"], sr["wilson_high"] = zip(*[S.wilson_ci(int(k), int(n)) for k, n in zip(sr["numstops"], sr["numstarts"])])
    # reconcile to Power BI: reference case G07 holds starts and cohort stops by market and channel for this cohort
    import json
    ref = json.loads((C.DAX_REF / "G07_market_channel_cohort.json").read_text(encoding="utf-8"))
    cols = ref["columns"]; im, is_, ik = cols.index("Subscribers[Market]"), cols.index("[@Subscriber Starts]"), cols.index("[@Cohort Stops]")
    pbi = pd.DataFrame([(r[im], int(r[is_] or 0), int(r[ik] or 0)) for r in ref["rows"]], columns=["Market", "starts", "stops"]).groupby("Market").sum()
    assert (pbi["starts"].to_numpy() == sr["numstarts"].to_numpy()).all() and (pbi["stops"].to_numpy() == sr["numstops"].to_numpy()).all()
    for i, r in sr.iterrows():
        for j, (s, col) in enumerate([("Stop rate", "stoprate"), ("CI lower", "conflower"), ("CI upper", "confupper")]):
            B.result("stop_rate_by_market", r["Market"], s, r[col], item_sort=i + 1, series_sort=j + 1, unit="rate")
    sr.style.format({c: "{:.1%}" for c in ["conflower", "confupper", "stoprate", "wilson_low", "wilson_high"]} | {"stderr": "{:.4f}", "numstarts": "{:,.0f}", "numstops": "{:,.0f}"})
    """)
    nb.code("""
    from itertools import combinations
    pw = []
    for a, b in combinations(range(len(sr)), 2):
        ra, rb = sr.iloc[a], sr.iloc[b]
        diff, z, p = S.two_prop_z(int(ra["numstops"]), int(ra["numstarts"]), int(rb["numstops"]), int(rb["numstarts"]))
        overlap = not (ra["conflower"] > rb["confupper"] or rb["conflower"] > ra["confupper"])
        pw.append(dict(pair=f"{ra['Market']} vs {rb['Market']}", difference_points=diff * 100, z=z, p=p, cohen_h=S.cohen_h(ra["stoprate"], rb["stoprate"]), intervals_overlap=overlap))
    pw = pd.DataFrame(pw); pw["p_holm"] = S.holm(pw["p"])
    fig, ax = plt.subplots(figsize=(8.2, 2.9))
    y = np.arange(len(sr))[::-1]
    ax.errorbar(sr["stoprate"] * 100, y, xerr=[(sr["stoprate"] - sr["conflower"]) * 100, (sr["confupper"] - sr["stoprate"]) * 100], fmt="o", color=C.OKABE["blue"], capsize=5, lw=2)
    for yi, r in zip(y, sr.itertuples()):
        ax.text(r.confupper * 100 + 0.6, yi, f"{r.stoprate:.1%}  (n = {int(r.numstarts):,})", va="center", fontsize=9)
    ax.set_yticks(y); ax.set_yticklabels(sr["Market"]); ax.set_ylim(-0.6, len(sr) - 0.4); ax.set_xlim(sr["conflower"].min() * 100 - 3, sr["confupper"].max() * 100 + 12)
    ax.set_xlabel("Stop rate with 95% confidence interval (%)"); ax.set_title("Subscribers who started on 26 Dec 2005: share stopped by market", loc="left"); ax.grid(axis="y", visible=False)
    viz.save(fig, "08_stop_rate_by_market")
    pw.style.format({"difference_points": "{:+.1f}", "z": "{:.2f}", "p": "{:.2g}", "p_holm": "{:.2g}", "cohen_h": "{:.2f}"})
    """)
    nb.md("### 4. Indexes across joins (pattern 8)")
    nb.code("""
    X = E.Dialect(lite)
    J1 = "SELECT o.OrderId, o.TotalPrice, c.HouseholdId, c.Gender FROM Orders o JOIN Customers c ON o.CustomerId = c.CustomerId WHERE o.State = 'MA'"
    def j3(X):
        return f'''SELECT {X.year("o.OrderDate")} AS yr, {X.month("o.OrderDate")} AS mon,
               AVG(CASE WHEN p.GroupName = 'CALENDAR' AND p.FullPrice < 100 THEN ol.UnitPrice END) AS avgcallt100,
               AVG(CASE WHEN p.GroupName = 'BOOK' AND p.FullPrice < 100 THEN ol.UnitPrice END) AS avgbooklt100
        FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId JOIN Products p ON ol.ProductId = p.ProductId
        WHERE p.GroupName IN ('CALENDAR', 'BOOK') GROUP BY 1, 2 ORDER BY yr, mon'''
    JOIN_DESIGNS = {
        "No index (temporary index per run)": [],
        "Join keys only": [("ix_j_cust", "Customers", "CustomerId"), ("ix_j_ord", "Orders", "OrderId"), ("ix_j_ol_prod", "OrderLines", "ProductId")],
        "Filter-first covering indexes": [("ix_j_cust", "Customers", "CustomerId, HouseholdId, Gender"), ("ix_j_ord_state", "Orders", "State, CustomerId, OrderId, TotalPrice"),
                                                         ("ix_j_ord", "Orders", "OrderId, OrderDate"), ("ix_j_prod", "Products", "GroupName, ProductId, FullPrice"),
                                                         ("ix_j_ol_prod", "OrderLines", "ProductId, OrderId, UnitPrice")],
    }
    for design, idx in JOIN_DESIGNS.items():
        E.drop_indexes(lite)
        for n_, t_, c_ in idx:
            E.create_index(lite, n_, t_, c_)
        role = "naive" if not idx else ("tuned" if "covering" in design else "alt")
        B.compare(8, "J1 orders from MA with customer", lite, {design: (role, J1)})
        B.compare(8, "J3 monthly average price, three tables", lite, {design: (role, j3(X))})
    E.drop_indexes(lite)
    B.compare(8, "J1 orders from MA with customer", duck, {"Columnar hash join (no index)": ("alt", J1)})
    B.compare(8, "J3 monthly average price, three tables", duck, {"Columnar hash join (no index)": ("alt", j3(E.Dialect(duck)))})
    j = B.bench_frame().query("pattern_no == 8")
    assert (j.groupby("test")["checksum"].nunique() == 1).all()
    for t, name in (("J1 orders from MA with customer", "08_join_two_tables"), ("J3 monthly average price, three tables", "08_join_three_tables")):
        viz.save(viz.bars(j[j["test"] == t].assign(variant=lambda d: d["engine"] + ": " + d["variant"]), {"J1": "Orders from Massachusetts joined to their customers", "J3": "Monthly average price across three tables"}[t[:2]]), name)
    j[["test", "engine", "variant", "median_ms", "iqr_ms", "plan_type"]]
    """)
    nb.code("""
    monthly = duck.execute(j3(E.Dialect(duck))).df()
    monthly["month"] = monthly["yr"].astype(int).astype(str) + "-" + monthly["mon"].astype(int).astype(str).str.zfill(2)
    for i, r in monthly.iterrows():
        B.result("avg_price_by_month", r["month"], "Calendars under $100", r["avgcallt100"], item_sort=i + 1, series_sort=1, unit="USD")
        B.result("avg_price_by_month", r["month"], "Books under $100", r["avgbooklt100"], item_sort=i + 1, series_sort=2, unit="USD")
    overall = duck.execute("SELECT AVG(CASE WHEN p.GroupName = 'CALENDAR' AND p.FullPrice < 100 THEN ol.UnitPrice END), AVG(CASE WHEN p.GroupName = 'BOOK' AND p.FullPrice < 100 THEN ol.UnitPrice END) FROM OrderLines ol JOIN Products p ON ol.ProductId = p.ProductId").fetchone()
    dax = io.dax_reference()
    assert abs(float(overall[0]) - float(dax["Avg Calendar Unit Price under 100"])) < 1e-4 and abs(float(overall[1]) - float(dax["Avg Book Unit Price under 100"])) < 1e-4
    x = pd.to_datetime(monthly["month"] + "-01")
    viz.save(viz.lines({"Books under $100": (x, monthly["avgbooklt100"].astype(float)), "Calendars under $100": (x, monthly["avgcallt100"].astype(float))},
                       "Average unit price by order month", "Order month", "Average unit price (USD)", markers=False,
                       styles={"Books under $100": {"color": C.OKABE["sky"]}, "Calendars under $100": {"color": C.OKABE["purple"]}}), "08_avg_price_by_month")
    print(f"overall averages: calendars {float(overall[0]):.4f}, books {float(overall[1]):.4f} (equal to the Power BI measures)")
    """)
    nb.md("## Conclusion")
    nb.code("""
    three = ["Q2 equality + range", "Q4 equality, group by units", "Q6 equality, sort by units"]
    r3 = order_ratio[three]
    h6 = bench.verdict(bool((r3 >= 2).all()), bool((r3 >= 2).any()))
    gap = pw[~pw["intervals_overlap"]]
    h12_ok = bool(len(gap) and (gap["difference_points"].abs() >= 2).any())
    def sp_design(test, slow, fast, engine="SQLite"):
        r, lo, hi = S.bootstrap_ratio(B.runs_of(test, slow, engine), B.runs_of(test, fast, engine))
        return dict(speedup=r, ci_low=lo, ci_high=hi)
    B.headline(7, sp_design("Q8 stop rate by market", "No index", "(StartDate, Market, StopType)"), "Stop rate for one start date in 5 million subscribers: no index vs covering index (SQLite)")
    B.headline(8, sp_design("J3 monthly average price, three tables", "No index (temporary index per run)", "Filter-first covering indexes"),
               "Three-table monthly average price: no index vs covering index portfolio (SQLite)")
    lite.close(); duck.close()
    B.hypothesis("H6", "P2 Indexing and sargability", "Composite index column order matters once a range, grouping or sort is involved.",
                 "(TotalPrice, NumUnits) at least 2x faster than (NumUnits, TotalPrice) on Q2, Q4 and Q6",
                 "reversed / equality-first runtime: " + ", ".join(f"{q.split(' ')[0]} {v:.1f}x" for q, v in r3.items()), h6,
                 f"Fastest design per query: {dict(best)}")
    B.hypothesis("H12", "P5 Business outcomes", "Stop rates differ by market for a single start cohort.",
                 "At least one pair of 95% intervals does not overlap, with a gap of at least 2 points",
                 "; ".join(f"{r.Market} {r.stoprate:.1%} [{r.conflower:.1%}, {r.confupper:.1%}]" for r in sr.itertuples()), bench.verdict(h12_ok),
                 "; ".join(f"{r.pair}: {r.difference_points:+.1f} pts, Holm p {r.p_holm:.2g}, h {r.cohen_h:.2f}" for r in pw.itertuples()))
    """)
    nb.md("""
    **Reading the result.** Both verdicts are computed above.

    * **The equality-first composite index `(TotalPrice, NumUnits)` beat no index on every query,** usually by a wide margin, and the single-column index on six of the seven queries (on the group-by-price query the single-column index was about 1.1x faster).
    * **Column order mattered, but less than expected where the hypothesis predicted it.** For the three queries with an equality on `TotalPrice`, the reversed index took 1.0x to 1.4x the runtime of the equality-first index (Q2 1.4x, Q4 1.2x, Q6 1.0x):
      `NumUnits` has few distinct values, so the engine can still reach the `TotalPrice = 0` entries cheaply inside each `NumUnits` group. None of the three reaches the 2x threshold set in advance, so H6 is rejected. (In development runs one ratio occasionally exceeded 2x, so the result is not robust either way.)
      Order mattered most elsewhere: grouping by price needs the index led by `TotalPrice`, and "range on price, sort by units" needs the index led by `NumUnits`, because an index can deliver rows in the order of its leading column only.
    * **A well-chosen index turns a 5-million-row scan into a lookup.** The stop-rate query for one start date reads a few thousand index entries instead of every subscriber, whichever composite design is used; with only three markets, leading with `Market` costs three short seeks instead of one.
    * **Across joins**, the row store builds a temporary index on every run when none exists. A permanent index on the join key removes that cost, and a covering index led by the filter column lets the filtered table drive the join. The gain is large for the selective two-table join (about 9x) and modest for the three-table aggregate (about 1.4x), which still reads most of the order lines; the columnar engine's hash join is faster than every indexed variant there.
    * **Business finding:** for the 26 December 2005 cohort the smallest market's stop rate is 13 to 14 points below the two larger markets'; the intervals do not overlap. The two larger markets are statistically indistinguishable.

    ## Recommendations
    * Design composite indexes from the workload and test the candidates; rules of thumb about column order did not predict the fastest design for these queries. Put equality filters first; when the filter is a range, lead with the column the query must read *in order* (group or sort) instead.
    * Add the selected columns to cover frequent queries.
    * For cohort analysis on the subscriber table, provide an index containing `StartDate` and `Market`.
    * Index join keys on the larger side of frequent joins, with the filter column first on the driving table; for large aggregating joins expect more from a columnar engine than from indexes.
    * Investigate why the smallest market retains this cohort better (plan mix, channel, tenure) before applying its practices elsewhere; one start date is one cohort.

    **Data caveats.** Stop status is as of the end of the data (28 Dec 2006), so the cohort has been observed for about one year. The normal-approximation
    interval is adequate at these sample sizes (the Wilson interval agrees to within a fraction of a point). Index build time and storage are not included in query timings.
    """)
    nb.close()
    return nb
