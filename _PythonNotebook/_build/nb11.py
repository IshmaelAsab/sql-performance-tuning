from nbtools import NB


def build():
    nb = NB(11, "window_shares")
    nb.md("""
    # 11 Window shares by state (code pattern 13)

    ## Introduction and hypotheses
    **Business question.** What share of its state's population does each ZIP code hold, and how concentrated is population within states?

    Pattern 13 carries no hypothesis of its own in the plan. It contributes evidence to the window-function pillar (H10 and H11 are tested in
    notebooks 12 and 13) and a business output: population concentration by state. Two descriptive checks are fixed in advance:

    | Check | Statement | Pass rule |
    |---|---|---|
    | W1 | The window form returns exactly the rows of the join form. | Equivalence check passes on both engines |
    | W2 | The window form is not slower than the join form. | Window runtime at most 1.1x the join runtime on both engines, on both tables tested |

    ## Review
    "Share of group total" is the most common analytic calculation. The join form computes the group totals in a derived table and joins them back;
    the window form (`SUM(...) OVER (PARTITION BY ...)`) keeps row-level detail and the group total in one pass. The same shape appears in DAX as a measure divided by
    the same measure with a filter removed (`ZIP Share of State Population` in the model).

    ## Methodology
    * **Engines:** SQLite and DuckDB, no indexes.
    * **Two sizes:** ZIP share of state population (32,989 rows, the reference example) and each order line's share of its order total (286,017 rows, the same shape on a larger table).
    * **Concentration:** Gini coefficient of ZIP populations within each state, the largest ZIP's share, and the Lorenz curve for the country. The largest share is reconciled to the Power BI measure `Top ZIP Share of State`.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Join form against window form")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    T = {
        "ZIP share of state population": {
            "Join to derived totals": ("naive", "SELECT zc.zcta5, zc.TotPop / s.StatePop FROM ZipCensus zc JOIN (SELECT zc.Stab, SUM(1.0 * zc.TotPop) AS StatePop FROM ZipCensus zc GROUP BY zc.Stab) s ON zc.Stab = s.Stab"),
            "Window SUM() OVER (PARTITION BY)": ("tuned", "SELECT zc.zcta5, zc.TotPop * 1.0 / SUM(zc.TotPop) OVER (PARTITION BY zc.Stab) FROM ZipCensus zc")},
        "Order line share of order total": {
            "Join to derived totals": ("naive", "SELECT ol.OrderLineId, ol.TotalPrice / NULLIF(s.OrderTotal, 0) FROM OrderLines ol JOIN (SELECT OrderId, SUM(1.0 * TotalPrice) AS OrderTotal FROM OrderLines GROUP BY OrderId) s ON ol.OrderId = s.OrderId"),
            "Window SUM() OVER (PARTITION BY)": ("tuned", "SELECT ol.OrderLineId, ol.TotalPrice * 1.0 / NULLIF(SUM(ol.TotalPrice) OVER (PARTITION BY ol.OrderId), 0) FROM OrderLines ol")},
    }
    for test, variants in T.items():
        for con in (lite, duck):
            display(B.compare(13, test, con, variants))
    bf = B.bench_frame()
    sp = B.speedups([(t, "Join to derived totals", "Window SUM() OVER (PARTITION BY)", e) for t in T for e in ("SQLite", "DuckDB")])
    sp["same_rows"] = [bool(bf[(bf["test"] == t) & (bf["engine"] == e) & (bf["variant_type"] == "tuned")]["result_match"].iloc[0]) for t, e in zip(sp["test"], sp["engine"])]
    for i, r in sp.iterrows():
        B.result("window_share_speedup", r["test"], r["engine"], r["speedup"], item_sort=i // 2 + 1, series_sort=1 if r["engine"] == "SQLite" else 2, unit="x")
    viz.save(viz.bars(bf.assign(variant=lambda d: d["engine"] + ", " + d["test"].str.split(" share").str[0] + ": " + d["variant"]), "Share of group total: join form and window form"), "11_window_vs_join")
    sp.style.format({"speedup": "{:.2f}x", "ci_low": "{:.2f}", "ci_high": "{:.2f}"})
    """)
    nb.md("### 2. Population concentration within states")
    nb.code("""
    z = duck.execute("SELECT zcta5, ZIPName, Stab, TotPop, TotPop * 1.0 / SUM(TotPop) OVER (PARTITION BY Stab) AS share FROM ZipCensus").df()
    dax = io.dax_reference()
    assert abs(z["share"].max() - float(dax["Top ZIP Share of State"])) < 1e-12 and int(z["TotPop"].sum()) == int(dax["Population"])
    st = z.groupby("Stab").agg(zips=("zcta5", "size"), population=("TotPop", "sum"), top_zip_share=("share", "max"),
                               gini=("TotPop", S.gini), top10_share=("share", lambda s: s.nlargest(10).sum())).reset_index()
    st = st.sort_values("gini", ascending=False).reset_index(drop=True)
    for i, r in st.iterrows():
        B.result("zip_concentration", r["Stab"], "Gini", r["gini"], item_sort=i + 1, series_sort=1)
        B.result("zip_concentration", r["Stab"], "Top ZIP share", r["top_zip_share"], item_sort=i + 1, series_sort=2)
        B.result("zip_concentration", r["Stab"], "Top 10 ZIP share", r["top10_share"], item_sort=i + 1, series_sort=3)
    print(f"{len(z):,} ZIP codes in {len(st)} states; largest single-ZIP share {z['share'].max():.2%} (equal to the Power BI measure)")
    pd.concat([st.head(6), st.tail(6)]).style.format({"population": "{:,}", "top_zip_share": "{:.2%}", "gini": "{:.3f}", "top10_share": "{:.1%}"})
    """)
    nb.code("""
    grid, lor = S.lorenz(z["TotPop"])
    g_all = S.gini(z["TotPop"])
    half = float(np.interp(0.5, lor, grid))
    for i, (a, b) in enumerate(zip(grid, lor)):
        B.result("zip_lorenz", f"{a:.2f}", "Cumulative population share", b, item_sort=i + 1)
    fig = viz.lines({"All ZIP codes": (grid * 100, lor * 100), "Perfect equality": (grid * 100, grid * 100)}, f"Half the population lives in {1 - half:.0%} of ZIP codes (Gini {g_all:.2f})",
                    "ZIP codes, smallest to largest (cumulative %)", "Cumulative share of population (%)", markers=False,
                    styles={"Perfect equality": {"color": C.OKABE["grey"], "ls": "--"}})
    viz.save(fig, "11_lorenz_population")
    top = st.sort_values("top_zip_share", ascending=False).head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    ax.barh(top["Stab"], top["top_zip_share"] * 100, color=C.OKABE["sky"])
    for yi, v in enumerate(top["top_zip_share"] * 100):
        ax.text(v + 0.1, yi, f"{v:.1f}%", va="center", fontsize=9)
    ax.set_xlabel("Largest ZIP code's share of state population (%)"); ax.set_title("States where one ZIP code holds the largest share of residents", loc="left"); ax.grid(axis="y", visible=False)
    ax.set_xlim(0, top["top_zip_share"].max() * 112)
    viz.save(fig, "11_top_zip_share_by_state")
    """)
    nb.code("""
    zs = z.merge(st[["Stab", "zips"]], on="Stab")
    zs["expected_share"] = 1 / zs["zips"]
    zs["times_expected"] = zs["share"] / zs["expected_share"]
    out = zs[zs["zips"] >= 50].sort_values("times_expected", ascending=False).head(10)[["zcta5", "ZIPName", "Stab", "TotPop", "share", "zips", "times_expected"]]
    for i, r in out.reset_index(drop=True).iterrows():
        B.result("zip_outliers", f"{r['zcta5']} {r['ZIPName']}", "times the average ZIP share", r["times_expected"], item_sort=i + 1, unit="x")
    out.style.format({"TotPop": "{:,}", "share": "{:.2%}", "times_expected": "{:,.0f}x"})
    """)
    nb.md("## Conclusion")
    nb.code("""
    w1 = bool(sp["same_rows"].all()); w2 = bool((sp["speedup"] >= 1 / 1.1).all())
    checks = pd.DataFrame([("W1", "Window form returns the rows of the join form", w1, f"{int(sp['same_rows'].sum())} of {len(sp)} comparisons identical"),
                           ("W2", "Window form is not slower than the join form", w2, "join / window runtime: " + ", ".join(f"{r.engine} {r.test.split(' ')[0]} {r.speedup:.2f}x" for r in sp.itertuples()))],
                          columns=["check", "statement", "passed", "evidence"])
    for _, c in checks.iterrows():
        B.result("pattern13_checks", c["check"], "passed", int(c["passed"]))
    big = sp[(sp["test"] == "Order line share of order total") & (sp["engine"] == "SQLite")].iloc[0]
    B.headline(13, dict(speedup=big["speedup"], ci_low=big["ci_low"], ci_high=big["ci_high"]), "Order line share of order total: join to derived totals vs window function (SQLite)")
    lite.close(); duck.close()
    checks
    """)
    nb.md("""
    **Reading the result.** The table above gives the outcome of both checks, computed from the measurements.

    * The window form and the join form return identical rows. The window form is shorter and cannot go wrong through a mismatched join key.
    * It ran within about 5% of the join form on the columnar engine and on the larger order-line table, but took about 1.2x the join form's time for ZIP shares on the row store, so check W2 fails: a window needs the rows of each partition together (a sort or a hash), a join needs a lookup structure on the totals. Neither is dramatically cheaper for this
      shape. The large gains from window functions come from the patterns in notebooks 12 and 13, where they replace *repeated* work.
    * **Business finding:** population is highly concentrated. Half of the residents live in a small fraction of ZIP codes, and in the least populous states a single ZIP code holds
      close to a tenth of the state.

    ## Recommendations
    * Use the window form for share-of-total calculations: one pass, no join to get wrong.
    * Do not expect a speed-up from it by itself; judge it on clarity and correctness.
    * Use the state concentration table when planning by ZIP code: in highly concentrated states a handful of ZIP codes cover most of the market.

    **Data caveats.** Census population is a snapshot (309.1 million in total). ZIP code areas vary greatly in size, so "share of state" reflects both settlement and how areas are drawn.
    The 51 "states" include the District of Columbia, which has few ZIP codes.
    """)
    nb.close()
    return nb
