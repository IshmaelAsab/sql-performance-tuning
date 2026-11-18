from nbtools import NB


def build():
    nb = NB(13, "price_records_holidays")
    nb.md("""
    # 13 Record-setting prices and the most recent holiday (code patterns 16 and 17)

    ## Introduction and hypotheses
    **Business questions.** How often does each product reach a new all-time maximum price? Which national holiday most recently preceded each order, and does demand change after a holiday?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H11 | Cumulative-max and carry-forward window rewrites beat correlated lookups. | Record-price days and most-recent-holiday assignment, each on both engines. **Supported** if the window form returns identical results **and** is at least 5x faster in all four combinations. Partly supported if in some. |
    | H13 | Order volume changes in the days after a national holiday. | Event study on daily orders, 2010 to 2015. **Supported** if average daily orders in the 7 days after a national holiday differ from other days by at least 10% after adjusting for year and weekday, with a permutation p-value below 0.05. Partly supported if only one of the two conditions holds. |

    ## Review
    * **Pattern 16.** The correlated form asks, for every order line, whether its unit price exceeds the maximum of all earlier lines of the same product. The window form computes a running maximum per product once and compares it with its previous value.
    * **Pattern 17.** The correlated form looks up, for every order, the latest national holiday on or before the order date. The window form merges orders and holidays into one time-ordered stream and carries the latest holiday date forward.

    ## Methodology
    * **Engines:** SQLite and DuckDB. The correlated forms need indexes in SQLite to be feasible (`OrderLines(ProductId, ShipDate, UnitPrice)`, `Calendar(HolidayType, Date)`); they are present for every variant of the test.
    * **Pattern 16 in SQLite** is timed on products whose id ends in 1 to 4 (about 40% of products); the correlated form is quadratic in the number of lines per product and the full table takes minutes per run. DuckDB runs the full table.
    * **Equivalence:** the printed window query counts a product's first ship date as a record; the correlated query cannot. Both definitions are compared.
    * **H13:** daily orders are divided by the average for the same year and weekday. The statistic is the mean of that index on days 1 to 7 after a national holiday against all other days. The permutation test shifts the holiday calendar by a random number of days (5,000 shifts), which preserves the autocorrelation of orders. A regression with year-month and weekday effects is a cross-check.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Record-setting price days (pattern 16)")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    def corr(where=""):
        return f'''SELECT ol.ProductId, COUNT(DISTINCT ol.ShipDate) AS cnt FROM OrderLines ol
                   WHERE {where} ol.UnitPrice > (SELECT MAX(ol2.UnitPrice) FROM OrderLines ol2 WHERE ol2.ProductId = ol.ProductId AND ol2.ShipDate < ol.ShipDate) GROUP BY ol.ProductId'''
    def win(first_day, where=""):
        cond = "prev_maxup IS NULL OR prev_maxup <> maxup" if first_day else "prev_maxup IS NOT NULL AND prev_maxup <> maxup"
        return f'''WITH ps AS (SELECT ProductId, ShipDate, MAX(MAX(UnitPrice)) OVER (PARTITION BY ProductId ORDER BY ShipDate) AS maxup FROM OrderLines ol {('WHERE ' + where.rstrip('AND ')) if where else ''} GROUP BY ProductId, ShipDate)
                   SELECT ProductId, COUNT(*) AS cnt FROM (SELECT ps.*, LAG(maxup) OVER (PARTITION BY ProductId ORDER BY ShipDate) AS prev_maxup FROM ps) ps WHERE {cond} GROUP BY ProductId'''
    display(B.compare(16, "record price days, all products", duck, {
        "Correlated subquery (price above every earlier price)": ("naive", corr()),
        "Window: running MAX + LAG": ("tuned", win(False)),
        "Window as printed (first day counts)": ("alt", win(True))}, n_rows=286017))
    E.create_index(lite, "ix_ol_prod_ship_price", "OrderLines", "ProductId, ShipDate, UnitPrice")
    SUB = "ol.ProductId % 10 BETWEEN 1 AND 4 AND "
    n_sub = lite.execute("SELECT count(*) FROM OrderLines ol WHERE " + SUB.rstrip("AND ")).fetchone()[0]
    display(B.compare(16, "record price days, 40% of products", lite, {
        "Correlated subquery (price above every earlier price)": ("naive", corr(SUB)),
        "Window: running MAX + LAG": ("tuned", win(False, SUB)),
        "Window as printed (first day counts)": ("alt", win(True, SUB))}, n_rows=n_sub, repeats=3))
    E.drop_indexes(lite)
    """)
    nb.code("""
    pph = io.table("ProductPriceHistory")
    per = pph.groupby("ProductId").agg(record_days=("IsRecordPrice", "sum"), ship_days=("ShipDayNo", "max")).reset_index()
    per["price_increases"] = per["record_days"] - 1
    dax = io.dax_reference()
    assert int(per["record_days"].sum()) == int(dax["Record Price Days"]) and int(per["price_increases"].sum()) == int(dax["Price Increase Days"])
    dist = per.groupby("record_days").agg(products=("ProductId", "size"), min_product=("ProductId", "min"), max_product=("ProductId", "max")).reset_index()
    for i, r in dist.iterrows():
        B.result("record_price_distribution", int(r["record_days"]), "products", r["products"], item_sort=int(r["record_days"]), unit="products")
    yearly = pph[pph["ShipDayNo"] > 1].assign(year=lambda t: pd.to_datetime(t["ShipDate"]).dt.year).groupby("year")["IsRecordPrice"].sum()
    for y_, v in yearly.items():
        B.result("price_increases_by_year", int(y_), "price increases to a new high", v, item_sort=int(y_), unit="days")
    prod = io.table("Products")[["ProductId", "GroupName"]]
    topi = per.merge(prod, on="ProductId").sort_values(["price_increases", "ship_days"], ascending=False).head(8)
    print(f"{int(per['record_days'].sum()):,} record days by the printed window definition; {int(per['price_increases'].sum()):,} price increases to a new high (both equal the Power BI measures)")
    print(f"{int((per['price_increases'] == 0).sum()):,} of {len(per):,} products never exceeded their first price")
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    ax.bar(dist["record_days"].astype(str), dist["products"], color=C.OKABE["sky"])
    for x, v in enumerate(dist["products"]):
        ax.text(x, v + dist["products"].max() * 0.015, f"{v:,}", ha="center", fontsize=9)
    ax.set_ylim(0, dist["products"].max() * 1.12); ax.set_xlabel("Record price days per product (first ship date included)"); ax.set_ylabel("Products")
    ax.set_title("Most products set a price once and never exceed it", loc="left"); ax.grid(axis="x", visible=False)
    viz.save(fig, "13_record_price_distribution")
    topi
    """)
    nb.md("### 2. Most recent national holiday per order (pattern 17)")
    nb.code("""
    Y = ("2015-01-01", "2015-12-31")
    CORR = f'''SELECT o.OrderId, o.OrderDate, (SELECT c.HolidayName FROM Calendar c WHERE c.Date <= o.OrderDate AND c.HolidayType = 'national' ORDER BY c.Date DESC LIMIT 1) AS HolidayName
               FROM Orders o WHERE o.OrderDate BETWEEN '{Y[0]}' AND '{Y[1]}' '''
    WIN = f'''WITH oc AS (SELECT o.OrderId, o.OrderDate, NULL AS HolidayDate, NULL AS HolidayName FROM Orders o WHERE o.OrderDate BETWEEN '{Y[0]}' AND '{Y[1]}'
                         UNION ALL SELECT NULL, c.Date, c.Date AS HolidayDate, c.HolidayName FROM Calendar c WHERE c.HolidayType = 'national' AND c.Date <= '{Y[1]}'),
              carried AS (SELECT OrderId, OrderDate, MAX(HolidayDate) OVER (ORDER BY OrderDate, OrderId NULLS FIRST) AS HolidayDate, HolidayName FROM oc),
              named AS (SELECT OrderId, OrderDate, HolidayDate, MAX(HolidayName) OVER (PARTITION BY HolidayDate) AS HolidayName FROM carried)
              SELECT OrderId, OrderDate, HolidayName FROM named WHERE OrderId IS NOT NULL'''
    ASOF = f'''SELECT o.OrderId, o.OrderDate, h.HolidayName FROM Orders o ASOF LEFT JOIN (SELECT Date, HolidayName FROM Calendar WHERE HolidayType = 'national') h ON o.OrderDate >= h.Date
               WHERE o.OrderDate BETWEEN '{Y[0]}' AND '{Y[1]}' '''
    E.create_index(lite, "ix_cal_type_date", "Calendar", "HolidayType, Date, HolidayName")
    display(B.compare(17, "most recent holiday, 2015 orders", lite, {"Correlated lookup (latest holiday per order)": ("naive", CORR), "Window carry-forward": ("alt", WIN)}, n_rows=31115))
    E.drop_indexes(lite)
    display(B.compare(17, "most recent holiday, 2015 orders", duck, {"Correlated lookup (latest holiday per order)": ("naive", CORR), "Window carry-forward": ("alt", WIN), "As-of join (engine feature)": ("tuned", ASOF)}, n_rows=31115))
    hol = duck.execute(f"SELECT HolidayName, count(*) AS orders, min(OrderDate) AS first_order, max(OrderDate) AS last_order FROM ({WIN}) t GROUP BY HolidayName ORDER BY first_order").df()
    for i, r in hol.iterrows():
        B.result("orders_by_recent_holiday_2015", r["HolidayName"], "orders", r["orders"], item_sort=i + 1, unit="orders")
    hol
    """)
    nb.md("### 3. H13: does demand change after a national holiday?")
    nb.code("""
    days = duck.execute('''SELECT c.Date, c.Year, c.Month, c.DOW, c.HolidayType, count(o.OrderId) AS orders
        FROM Calendar c LEFT JOIN Orders o ON o.OrderDate = c.Date WHERE c.Date BETWEEN '2010-01-01' AND '2015-12-31' GROUP BY ALL ORDER BY c.Date''').df()
    is_h = (days["HolidayType"] == "national").to_numpy()
    def since(flags):
        last = np.where(flags, np.arange(len(flags)), -10**6)
        return np.arange(len(flags)) - np.maximum.accumulate(last)
    days["k"] = since(is_h)
    days["index"] = days["orders"] / days.groupby(["Year", "DOW"])["orders"].transform("mean")
    # reconcile daily counts to Power BI (reference case G15: orders by days since national holiday, 2010-2015)
    import json
    ref = json.loads((C.DAX_REF / "G15_days_since_holiday.json").read_text(encoding="utf-8"))
    ik, io_ = ref["columns"].index("Calendar[Days Since National Holiday]"), ref["columns"].index("[@Orders]")
    pbi = {int(r[ik]): int(r[io_] or 0) for r in ref["rows"]}
    mine = days.groupby("k")["orders"].sum()
    assert all(pbi.get(int(k), 0) == int(v) for k, v in mine.items()), "orders by days-since-holiday differ from Power BI"
    def effect(k):
        post = (k >= 1) & (k <= 7)
        return days.loc[post, "index"].mean() / days.loc[~post, "index"].mean() - 1
    obs = effect(days["k"].to_numpy())
    r = S.rng(13)
    perm = np.array([effect(since(np.roll(is_h, int(s)))) for s in r.integers(8, len(days) - 8, 5000)])
    p_perm = float(((np.abs(perm) >= abs(obs)).sum() + 1) / (len(perm) + 1))
    import statsmodels.formula.api as smf
    reg = days.assign(post7=((days["k"] >= 1) & (days["k"] <= 7)).astype(int), ym=days["Year"].astype(str) + "-" + days["Month"].astype(str), lo=np.log1p(days["orders"]))
    fit = smf.ols("lo ~ post7 + ym + DOW", reg).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
    coef, lo_, hi_ = fit.params["post7"], *fit.conf_int().loc["post7"]
    print(f"days analysed: {len(days):,} ({int(is_h.sum())} national holidays); daily orders reconcile to Power BI at every days-since-holiday value")
    print(f"index on days 1-7 after a holiday vs other days: {obs:+.1%}; permutation p = {p_perm:.4f}")
    print(f"regression cross-check (year-month and weekday effects, HAC errors): {np.expm1(coef):+.1%} [{np.expm1(lo_):+.1%}, {np.expm1(hi_):+.1%}], p = {fit.pvalues['post7']:.4f}")
    """)
    nb.code("""
    prof = days[days["k"] <= 28].groupby("k").agg(index=("index", "mean"), days=("Date", "size")).reset_index()
    for i, r_ in prof.iterrows():
        B.result("holiday_event_study", int(r_["k"]), "Order index (1 = same year and weekday average)", r_["index"], item_sort=int(r_["k"]) + 1)
    fig, ax = plt.subplots(figsize=(8.2, 3.8))
    cols = [C.OKABE["blue"] if 1 <= k <= 7 else C.OKABE["grey"] for k in prof["k"]]
    ax.bar(prof["k"], prof["index"], color=cols)
    ax.axhline(1, color="black", lw=0.8)
    ax.set_xlabel("Days since the most recent national holiday (0 = the holiday)"); ax.set_ylabel("Order index (1 = average for year and weekday)")
    ax.set_title("Orders vs weekday average, by days since a national holiday", loc="left"); ax.grid(axis="x", visible=False)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=C.OKABE["blue"]), plt.Rectangle((0, 0), 1, 1, color=C.OKABE["grey"])], ["days 1 to 7 after", "other days"], loc="upper right", fontsize=8, frameon=True)
    viz.save(fig, "13_holiday_event_study")
    by_h = days[is_h].merge(io.table("Calendar")[["Date", "HolidayName"]].assign(Date=lambda t: pd.to_datetime(t["Date"])), left_on=pd.to_datetime(days[is_h]["Date"]), right_on="Date", suffixes=("", "_c"))
    names = by_h["HolidayName"].to_numpy()
    idx = np.flatnonzero(is_h)
    rows = []
    for nm in sorted(set(names)):
        post = np.concatenate([np.arange(i + 1, min(i + 8, len(days))) for i, n_ in zip(idx, names) if n_ == nm])
        rows.append(dict(holiday=nm, occurrences=int((names == nm).sum()), index_days_1_to_7=float(days["index"].to_numpy()[post].mean())))
    by_holiday = pd.DataFrame(rows).sort_values("index_days_1_to_7", ascending=False).reset_index(drop=True)
    for i, r_ in by_holiday.iterrows():
        B.result("holiday_effect_by_holiday", r_["holiday"], "Order index, days 1 to 7 after", r_["index_days_1_to_7"], item_sort=i + 1)
    by_holiday.style.format({"index_days_1_to_7": "{:.2f}"})
    """)
    nb.md("## Conclusion")
    nb.code("""
    bf = B.bench_frame()
    specs = [("record price days, all products", "Correlated subquery (price above every earlier price)", "Window: running MAX + LAG", "DuckDB"),
             ("record price days, 40% of products", "Correlated subquery (price above every earlier price)", "Window: running MAX + LAG", "SQLite"),
             ("most recent holiday, 2015 orders", "Correlated lookup (latest holiday per order)", "Window carry-forward", "SQLite"),
             ("most recent holiday, 2015 orders", "Correlated lookup (latest holiday per order)", "Window carry-forward", "DuckDB")]
    sp = B.speedups(specs)
    sp["same_result"] = [bool(bf[(bf["test"] == t) & (bf["engine"] == e) & (bf["variant"] == v)]["result_match"].iloc[0]) for t, v, e in zip(sp["test"], sp["tuned"], sp["engine"])]
    printed_same = bool(bf[bf["variant"] == "Window as printed (first day counts)"]["result_match"].any())
    ok = (sp["speedup"] >= 5) & sp["same_result"]
    for i, r_ in sp.iterrows():
        B.result("window_rewrite_speedup", r_["test"], r_["engine"], r_["speedup"], item_sort=i + 1, unit="x")
    display(sp[["test", "engine", "speedup", "ci_low", "ci_high", "same_result"]].style.format({"speedup": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"}))
    B.headline(16, B.speedup(*specs[1]), "Record price days on 40% of products: correlated subquery vs window function (SQLite, index present)")
    B.headline(17, B.speedup(*specs[2]), "Most recent holiday for 2015 orders: correlated lookup vs window carry-forward (SQLite, index present)")
    short = lambda d: d["engine"] + ": " + d["variant"].str.replace(" (price above every earlier price)", "").str.replace(" (latest holiday per order)", "")
    viz.save(viz.bars(bf[bf["pattern_no"] == 16].assign(variant=short), "Record price days: correlated subquery vs window"), "13_record_days_correlated_vs_window")
    viz.save(viz.bars(bf[bf["pattern_no"] == 17].assign(variant=short), "Most recent holiday, 2015 orders: three methods"), "13_holiday_correlated_vs_window")
    lite.close(); duck.close()
    B.hypothesis("H11", "P4 Window functions and event logic", "Cumulative-max and carry-forward window rewrites beat correlated lookups.",
                 "Identical results and >= 5x faster in all four pattern-engine combinations",
                 "; ".join(f"{r_.test.split(',')[0]} on {r_.engine}: {r_.speedup:,.1f}x" + ("" if r_.same_result else " (different result)") for r_ in sp.itertuples()),
                 bench.verdict(bool(ok.all()), bool(ok.any())),
                 f"The window query as printed counts each product's first ship date; identical to the correlated form: {printed_same}")
    part_e, part_p = abs(obs) >= 0.10, p_perm < 0.05
    B.hypothesis("H13", "P5 Business outcomes", "Order volume changes in the days after a national holiday.",
                 "|effect| >= 10% on days 1-7 after a holiday (year and weekday adjusted) and permutation p < 0.05",
                 f"effect {obs:+.1%}, permutation p = {p_perm:.4f}; regression cross-check {np.expm1(coef):+.1%} [{np.expm1(lo_):+.1%}, {np.expm1(hi_):+.1%}]",
                 bench.verdict(part_e and part_p, part_e or part_p), f"{int(is_h.sum())} national holidays, 2010-2015; strongest and weakest holidays listed in the notebook")
    """)
    nb.md("""
    **Reading the result.** Both verdicts are computed above.

    * **Record-price days: the window rewrite wins clearly on both engines.** The correlated form looks back over all earlier lines of the product for every line, so its cost grows with the square of the lines per product;
      the window form makes one ordered pass. The gain is an order of magnitude or more.
    * **Most recent holiday: the correlated lookup was the faster form.** With an index on the holiday calendar, each order finds its holiday in one short seek, while the window form has to sort orders and holidays together.
      This is the case the reference itself calls "reasonable if the calendar table is small and well indexed". The window rewrite is not a universal improvement; H11 is only partly supported.
    * **Where the engine offers an as-of join, that was the fastest and most direct form** for "most recent X as of each row".
    * **The two record-price queries in the reference do not count the same thing.** The window query counts a product's first ship date as a "record"; the correlated query counts only days on which the price rose above every earlier price.
      The second is the business meaning of a price increase. Most products never have one.
    * **Holiday effect: not established.** Orders in the week after a national holiday are higher on the simple index, but the permutation test does not rule out chance, and the excess is concentrated after Thanksgiving, New Year and Christmas, that is, in the seasonal peak.
      Once year-month effects are included in the regression, the estimate is small and its interval includes zero. The hypothesis table reports this as partly supported under the pre-set rule (large point estimate, no statistical support); it should not be read as evidence of a holiday effect.

    ## Recommendations
    * Replace per-row "look back over history" subqueries with running aggregates (`MAX() OVER`, `LAG`).
    * Keep a correlated or as-of lookup for "latest reference row" questions when the reference table is small and indexed; do not rewrite it as a window by default.
    * Define "record price" explicitly (with or without the first price) before publishing the number; the two definitions differ by one per product.
    * Do not plan on a general post-holiday uplift. Treat the fourth quarter as seasonality and model it as such.

    **Data caveats.** The row-store timing for pattern 16 covers 40% of products. Unit price changes can reflect discounts and campaign pricing as well as list-price changes. The event study covers six years and 54 holidays; individual
    holidays have only six occurrences each, so the by-holiday table is descriptive.
    """)
    nb.close()
    return nb
