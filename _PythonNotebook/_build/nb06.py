from nbtools import NB


def build():
    nb = NB(6, "index_basics_ordering")
    nb.md("""
    # 06 Index basics, ordering and aggregation (code patterns 4 and 5)

    ## Introduction and hypotheses
    **Business question.** When does a single-column index pay off, and when does it stop paying?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H4 | An index helps selective predicates, but the benefit disappears as selectivity falls. | Seek versus scan across a selectivity ladder. **Supported** if the index is at least 5x faster for predicates matching under 1% of rows **and** a break-even point exists below 100% (the forced index is slower than the scan somewhere). Partly supported if only one holds. |

    ## Review
    Patterns 4 and 5 introduce the B-tree index on `OrderLines(TotalPrice)`: equality (`= 0`), a second non-indexed predicate applied after
    the seek, index-only counting, range and `IN` predicates, then ordered access for `TOP n ... ORDER BY`, `WITH TIES`, `GROUP BY` and `MIN`/`MAX`.
    The equality predicate `TotalPrice = 0` matches 44,852 of 286,017 lines (15.7%): frequent enough that an index is not an obvious win.

    ## Methodology
    * **Engine:** SQLite, the row store with B-tree indexes. (DuckDB scans columns and has no comparable seek path; it is the comparison engine in other notebooks.)
    * **Forcing the path:** `NOT INDEXED` forces a table scan; `INDEXED BY` forces the index. The optimiser's own choice is timed as well.
    * **Selectivity ladder:** equality predicates on prices of increasing frequency, then range predicates up to 100% of rows; each returns full rows (`SELECT *`), so every match needs a row lookup.
    * **Break-even:** the selectivity at which forced index and scan take the same time, by log-linear interpolation between ladder steps.
    * Indexes are created at the start and dropped at the end.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Selectivity profile of `TotalPrice`")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    N = lite.execute("SELECT count(*) FROM OrderLines").fetchone()[0]
    bands = pd.read_sql_query('''SELECT CASE WHEN TotalPrice = 0 THEN '1 Free (0)' WHEN TotalPrice < 10 THEN '2 0.01-9.99' WHEN TotalPrice < 25 THEN '3 10-24.99'
        WHEN TotalPrice < 50 THEN '4 25-49.99' WHEN TotalPrice < 100 THEN '5 50-99.99' WHEN TotalPrice < 200 THEN '6 100-199.99'
        WHEN TotalPrice < 500 THEN '7 200-499.99' ELSE '8 500 and over' END AS band, count(*) AS lines FROM OrderLines GROUP BY 1 ORDER BY 1''', lite)
    bands["share"] = bands["lines"] / N
    freq = pd.read_sql_query("SELECT TotalPrice, count(*) AS n FROM OrderLines GROUP BY TotalPrice", lite)
    dax = io.dax_reference()
    assert len(freq) == int(dax["Distinct Line Prices"]) and int(freq.loc[freq["TotalPrice"] == 0, "n"].iloc[0]) == int(dax["Free Lines"])
    for i, r in bands.iterrows():
        B.result("price_band_share", r["band"][2:], "share of lines", r["share"], item_sort=i + 1, unit="share")
    print(f"{N:,} lines, {len(freq):,} distinct prices; median lines per price {freq['n'].median():.0f}; {int((freq['n'] == 1).sum()):,} prices occur once; top price value covers {freq['n'].max() / N:.1%}")
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    ax.bar(bands["band"].str[2:], bands["share"] * 100, color=C.OKABE["sky"])
    for x, v in enumerate(bands["share"] * 100):
        ax.text(x, v + 0.6, f"{v:.1f}%", ha="center", fontsize=9)
    ax.set_ylabel("Share of order lines (%)"); ax.set_xlabel("Order line total price (USD)"); ax.set_title("One price value (0) holds 15.7% of all lines", loc="left"); ax.grid(axis="x", visible=False)
    ax.set_ylim(0, bands["share"].max() * 118); plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    viz.save(fig, "06_price_selectivity")
    """)
    nb.md("### 2. Equality, residual predicate and index-only counting (pattern 4)")
    nb.code("""
    E.create_index(lite, "ix_ol_totalprice", "OrderLines", "TotalPrice")
    IX = "INDEXED BY ix_ol_totalprice"
    def three(where, cols="*"):
        return {"Table scan (no index)": ("naive", f"SELECT {cols} FROM OrderLines NOT INDEXED WHERE {where}"),
                "Index on TotalPrice (forced)": ("tuned", f"SELECT {cols} FROM OrderLines {IX} WHERE {where}"),
                "Optimiser's choice": ("alt", f"SELECT {cols} FROM OrderLines WHERE {where}")}
    t4 = pd.concat([
        B.compare(4, "equality, full rows", lite, three("TotalPrice = 0"), n_rows=N),
        B.compare(4, "equality + residual predicate", lite, three("TotalPrice = 0 AND NumUnits > 1"), n_rows=N),
        B.compare(4, "index-only count", lite, three("TotalPrice = 0", "COUNT(*)"), n_rows=N),
        B.compare(4, "range count", lite, three("TotalPrice BETWEEN 100 AND 200", "COUNT(*)"), n_rows=N),
        B.compare(4, "IN-list count", lite, three("TotalPrice IN (0, 20, 100)", "COUNT(*)"), n_rows=N)])
    assert t4["result_match"].all()
    t4
    """)
    nb.md("### 3. Selectivity ladder: where the index stops paying")
    nb.code("""
    targets = [1, 10, 100, 1000, 5000, 15000]
    ladder = []
    for tgt in targets:                                   # equality on a price whose frequency is closest to the target
        r = freq[freq["TotalPrice"] > 0].assign(d=lambda x: (np.log(x["n"]) - np.log(tgt)).abs()).sort_values(["d", "TotalPrice"]).iloc[0]
        ladder.append((f"TotalPrice = {r['TotalPrice']:g}", int(r["n"])))
    ladder.append(("TotalPrice = 0", int(freq.loc[freq["TotalPrice"] == 0, "n"].iloc[0])))
    for q in (0.70, 0.50, 0.25, 0.0):                     # range predicates for the high-selectivity end
        cut = float(np.quantile(io.table("OrderLines")["TotalPrice"].astype(float), q)) if q else 0.0
        where = f"TotalPrice >= {cut:g}"
        ladder.append((where, lite.execute(f"SELECT count(*) FROM OrderLines WHERE {where}").fetchone()[0]))
    rows = []
    for where, n in ladder:
        B.compare(4, "ladder: " + where, lite, {"Table scan": ("naive", f"SELECT * FROM OrderLines NOT INDEXED WHERE {where}"),
                                              "Index seek + row lookup": ("tuned", f"SELECT * FROM OrderLines {IX} WHERE {where}")}, n_rows=N)
        sp = B.speedup("ladder: " + where, "Table scan", "Index seek + row lookup", "SQLite")
        rows.append(dict(predicate=where, rows_matched=n, selectivity=n / N, scan_ms=np.median(B.runs_of("ladder: " + where, "Table scan", "SQLite")),
                         index_ms=np.median(B.runs_of("ladder: " + where, "Index seek + row lookup", "SQLite")), speedup=sp["speedup"], ci_low=sp["ci_low"], ci_high=sp["ci_high"]))
    lad = pd.DataFrame(rows).sort_values("selectivity").reset_index(drop=True)
    for i, r in lad.iterrows():
        B.result("selectivity_ladder", f"{r['selectivity']:.4%}", "Table scan", r["scan_ms"], item_sort=i + 1, series_sort=1, unit="ms")
        B.result("selectivity_ladder", f"{r['selectivity']:.4%}", "Index seek + row lookup", r["index_ms"], item_sort=i + 1, series_sort=2, unit="ms")
        B.result("selectivity_speedup", f"{r['selectivity']:.4%}", "index speed-up", r["speedup"], item_sort=i + 1, unit="x")
    lad.style.format({"rows_matched": "{:,}", "selectivity": "{:.3%}", "scan_ms": "{:,.2f}", "index_ms": "{:,.3f}", "speedup": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"})
    """)
    nb.code("""
    x, y = lad["selectivity"].to_numpy(), lad["speedup"].to_numpy()
    cross = [i for i in range(len(x) - 1) if (y[i] - 1) * (y[i + 1] - 1) < 0]
    if cross:
        i = cross[0]
        break_even = float(np.exp(np.interp(0, [np.log(y[i + 1]), np.log(y[i])], [np.log(x[i + 1]), np.log(x[i])])))
    else:
        break_even = None
    ser = {"Table scan": (x * 100, lad["scan_ms"].to_numpy()), "Index seek + row lookup": (x * 100, lad["index_ms"].to_numpy())}
    fig = viz.lines(ser, "Returning full rows: index cost rises with every row fetched",
                    "Rows matched by the predicate, % of table (log scale)", "Median runtime, ms (log scale)", logx=True, logy=True,
                    styles={"Table scan": {"color": C.ROLE_COLOUR["naive"]}, "Index seek + row lookup": {"color": C.ROLE_COLOUR["tuned"]}})
    if break_even:
        fig.axes[0].axvline(break_even * 100, color=C.OKABE["black"], ls="--", lw=1)
        fig.axes[0].text(break_even * 100, fig.axes[0].get_ylim()[0] * 1.6, f" break-even {break_even:.0%}", color=C.OKABE["black"], fontsize=9, ha="right", rotation=90, va="bottom")
    viz.save(fig, "06_seek_vs_scan_breakeven")
    print("break-even selectivity:", f"{break_even:.1%}" if break_even else "none: the forced index was never slower than the scan")
    """)
    nb.md("### 4. Ordered access: top-N, ties, MIN/MAX and GROUP BY (pattern 5)")
    nb.code("""
    topn = []
    for k in (1, 10, 100, 1000, 10000, 100000):
        B.compare(5, f"top {k:,} by price", lite, {
            "Scan and sort": ("naive", f"SELECT * FROM OrderLines NOT INDEXED ORDER BY TotalPrice DESC LIMIT {k}"),
            "Walk the index": ("tuned", f"SELECT * FROM OrderLines {IX} ORDER BY TotalPrice DESC LIMIT {k}")}, n_rows=N, check=False)
        sp = B.speedup(f"top {k:,} by price", "Scan and sort", "Walk the index", "SQLite")
        topn.append(dict(k=k, sort_ms=np.median(B.runs_of(f"top {k:,} by price", "Scan and sort", "SQLite")),
                         index_ms=np.median(B.runs_of(f"top {k:,} by price", "Walk the index", "SQLite")), speedup=sp["speedup"], ci_low=sp["ci_low"], ci_high=sp["ci_high"]))
    topn = pd.DataFrame(topn)
    for i, r in topn.iterrows():
        B.result("topn_runtime", int(r["k"]), "Scan and sort", r["sort_ms"], item_sort=i + 1, series_sort=1, unit="ms")
        B.result("topn_runtime", int(r["k"]), "Walk the index", r["index_ms"], item_sort=i + 1, series_sort=2, unit="ms")
    topn.style.format({"k": "{:,}", "sort_ms": "{:,.2f}", "index_ms": "{:,.3f}", "speedup": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"})
    """)
    nb.code("""
    viz.save(viz.lines({"Scan and sort": (topn["k"], topn["sort_ms"]), "Walk the index": (topn["k"], topn["index_ms"])},
                       "Top-N by price: the index answers small N almost for free", "N rows requested (log scale)", "Median runtime, ms (log scale)", logx=True, logy=True,
                       styles={"Scan and sort": {"color": C.ROLE_COLOUR["naive"]}, "Walk the index": {"color": C.ROLE_COLOUR["tuned"]}}), "06_topn_cost")
    ties = B.compare(5, "top 2 with ties", lite, {
        "IN (top-2 subquery), scan": ("naive", "SELECT * FROM OrderLines NOT INDEXED WHERE TotalPrice IN (SELECT TotalPrice FROM OrderLines NOT INDEXED ORDER BY TotalPrice DESC LIMIT 2)"),
        "Boundary value from the index": ("tuned", f"SELECT * FROM OrderLines {IX} WHERE TotalPrice >= (SELECT TotalPrice FROM OrderLines {IX} ORDER BY TotalPrice DESC LIMIT 1 OFFSET 1)")}, n_rows=N)
    agg = pd.concat([
        B.compare(5, "MIN(TotalPrice)", lite, {"Table scan": ("naive", "SELECT MIN(TotalPrice) FROM OrderLines NOT INDEXED"), "Index edge": ("tuned", "SELECT MIN(TotalPrice) FROM OrderLines")}, n_rows=N),
        B.compare(5, "lowest non-free price", lite, {"Table scan": ("naive", "SELECT MIN(TotalPrice) FROM OrderLines NOT INDEXED WHERE TotalPrice > 0"),
                                                    "Index seek": ("tuned", f"SELECT MIN(TotalPrice) FROM OrderLines {IX} WHERE TotalPrice > 0")}, n_rows=N),
        B.compare(5, "GROUP BY TotalPrice", lite, {"Scan and hash/sort": ("naive", "SELECT TotalPrice, COUNT(*) FROM OrderLines NOT INDEXED GROUP BY TotalPrice"),
                                                  "Ordered covering index": ("tuned", f"SELECT TotalPrice, COUNT(*) FROM OrderLines {IX} GROUP BY TotalPrice")}, n_rows=N)])
    assert ties["result_match"].all() and agg["result_match"].all()
    assert ties["result_rows"].iloc[0] == int(dax["Top-2 Price Lines with Ties"])
    pd.concat([ties, agg])
    """)
    nb.md("## Conclusion")
    nb.code("""
    low = lad[lad["selectivity"] < 0.01]
    part_a = bool((low["speedup"] >= 5).all())
    part_b = break_even is not None
    worst = lad.iloc[-1]
    stat = (f"below 1% selectivity the index is {low['speedup'].min():,.0f}x to {low['speedup'].max():,.0f}x faster; "
            + (f"break-even at {break_even:.0%} of rows; " if part_b else "no break-even: ")
            + f"at 100% of rows the forced index takes {worst['index_ms'] / worst['scan_ms']:.2f}x the scan time")
    best = lad.iloc[0]
    B.headline(4, B.speedup("ladder: " + best["predicate"], "Table scan", "Index seek + row lookup", "SQLite"), f"Equality lookup matching {best['rows_matched']} row(s): table scan vs index seek (SQLite)")
    B.headline(5, B.speedup("top 10 by price", "Scan and sort", "Walk the index", "SQLite"), "Top 10 order lines by price: scan and sort vs index walk (SQLite)")
    E.drop_indexes(lite); lite.close(); duck.close()
    B.hypothesis("H4", "P2 Indexing and sargability", "An index helps selective predicates, but the benefit disappears as selectivity falls.",
                 ">= 5x below 1% selectivity and a break-even below 100%", stat, bench.verdict(part_a and part_b, part_a or part_b),
                 f"TotalPrice = 0 (15.7% of rows): index speed-up {lad.loc[lad['predicate'] == 'TotalPrice = 0', 'speedup'].iloc[0]:.2f}x for full rows; index-only COUNT(*) is far cheaper")
    """)
    nb.md("""
    **Reading the result.** The verdict is computed above. What the measurements show:

    * **Selectivity decides.** For a predicate that matches 1 to 100 rows the index is 67x to 174x faster than reading the table, and still about 10x faster at 0.34% of rows (the exact multiples are in the ladder table).
      The advantage shrinks as more rows match, because each match costs a separate row lookup.
    * **The scan's cost changes far less.** It reads the whole table every time, so it takes about 25 ms for a few rows; its cost then rises with the rows it must return (131 ms at 15.7%, 765 ms at 100%), while the index's row lookups grow faster still (1,262 ms at 100%).
    * **Covering beats seeking.** When the query needs only the indexed column (`COUNT(*)`, `MIN`, `GROUP BY TotalPrice`), the index answers alone and stays ahead even at low selectivity.
    * **Ordered access makes small top-N nearly free**; the benefit fades as N grows (253x at N = 10, 2.3x at N = 100,000), although walking the index was still faster at the largest N tested.
    * The optimiser chose the index plan in all five equality and range tests. Where the predicate keeps 15.7% of rows and full rows are returned, that choice is only marginally better than a scan (1.1x when forced), so the optimiser's choice is not a guarantee of a large gain.

    ## Recommendations
    * Index columns used in highly selective filters and in "top / latest / lowest" queries.
    * Do not expect an index to help a filter that keeps a large share of the table; prefer a covering index or accept the scan.
    * Keep statistics fresh (`ANALYZE` here, statistics maintenance on a server) so that the optimiser can make the seek-or-scan choice itself; avoid index hints in production code.

    **Data caveats.** All data fits in memory, so row lookups are cheap; on a disk-bound server each lookup can be a random read and the
    break-even moves to a much lower selectivity. `WITH TIES` does not exist in SQLite; the boundary-value form returns the same rows.
    """)
    nb.close()
    return nb
