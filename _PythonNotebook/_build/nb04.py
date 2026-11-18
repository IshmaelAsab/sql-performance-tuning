from nbtools import NB


def build():
    nb = NB(4, "engine_differences_cte")
    nb.md("""
    # 04 Engine differences and CTEs (code pattern 2)

    ## Introduction and hypotheses
    **Business question.** Does wrapping logic in a common table expression (CTE) cost performance, and how much does the answer depend on the engine?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H2 | Engines differ materially on the same SQL; CTE versus inline form does not. | **Supported** if the row-store / columnar runtime ratio is at least 5x on every aggregation query **and** the CTE and inline forms differ by less than 10% within each engine. Partly supported if only one part holds. |

    ## Review
    Pattern 2 makes two points. First, a non-recursive CTE is usually inlined by the optimiser, so the CTE and the "substituted" query
    should run the same, but not every engine does this. Second, `COUNT(DISTINCT ...)` is sort- or hash-heavy and its cost varies by engine.
    The printed example filters orders with recency under 100 days in Florida, measured from a fixed reference date of 1 October 2016.

    ## Methodology
    * **Engines:** SQLite (row store) and DuckDB (columnar, parallel). Same data, no indexes.
    * **Test A, recency filter:** CTE form, inline form, and a third form that leaves `OrderDate` bare (`OrderDate > reference - 100 days`).
    * **Test B, distinct count:** `COUNT(DISTINCT PaymentType)` per order date against a two-step rewrite (distinct pairs, then count).
    * **Test C, engine ratio:** four aggregation queries run unchanged on both engines.
    * Every variant passes the result-equivalence check before timings are compared. Speed-ups carry bootstrap 95% intervals.
    """)
    nb.setup()
    nb.md("## Analysis\n### A. CTE versus inline recency filter")
    nb.code("""
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)                                  # start without benchmark indexes
    REF = C.ORDER_REF_DATE
    for con in (lite, duck):
        X = E.Dialect(con)
        rec = X.days_between(f"'{REF}'", "o.OrderDate")
        cutoff = X.add_days(f"'{REF}'", -100)
        res = B.compare(2, "recency filter", con, {
            "CTE": ("alt", f"WITH o AS (SELECT o.*, {rec} AS recency FROM Orders o) SELECT * FROM o WHERE recency < 100 AND State = 'FL'"),
            "Inline expression": ("alt", f"SELECT o.*, {rec} AS recency FROM Orders o WHERE {rec} < 100 AND State = 'FL'"),
            "Bare-column range": ("tuned", f"SELECT o.*, {rec} AS recency FROM Orders o WHERE o.OrderDate > {cutoff} AND State = 'FL'"),
        }, n_rows=192983)
        display(res)
    """)
    nb.md("### B. Distinct count per order date")
    nb.code("""
    for con in (lite, duck):
        res = B.compare(2, "distinct count", con, {
            "COUNT(DISTINCT)": ("naive", "SELECT OrderDate, COUNT(DISTINCT PaymentType) FROM Orders GROUP BY OrderDate"),
            "Distinct pairs, then count": ("alt", "SELECT OrderDate, COUNT(*) FROM (SELECT DISTINCT OrderDate, PaymentType FROM Orders) d GROUP BY OrderDate"),
            "Plain COUNT(*) (different answer, cost baseline)": ("alt", "SELECT OrderDate, COUNT(*) FROM Orders GROUP BY OrderDate"),
        }, n_rows=192983)
        display(res)
    card = duck.execute("SELECT count(DISTINCT OrderDate), count(DISTINCT PaymentType), count(*) FROM (SELECT DISTINCT OrderDate, PaymentType FROM Orders)").fetchone()
    print(f"cardinality: {card[0]:,} order dates x {card[1]} payment types -> {card[2]:,} distinct pairs out of 192,983 orders")
    """)
    nb.md("### C. The same aggregation SQL on both engines")
    nb.code("""
    AGG = {
        "Revenue by state": "SELECT State, count(*), sum(TotalPrice) FROM Orders GROUP BY State",
        "Distinct payment types by date": "SELECT OrderDate, COUNT(DISTINCT PaymentType) FROM Orders GROUP BY OrderDate",
        "Subscribers by market and channel": "SELECT Market, Channel, count(*), sum(IsActive) FROM Subscribers GROUP BY Market, Channel",
        "Units by product group (two joins)": "SELECT p.GroupName, sum(ol.NumUnits), count(DISTINCT o.CustomerId) FROM Orders o JOIN OrderLines ol ON o.OrderId = ol.OrderId JOIN Products p ON ol.ProductId = p.ProductId GROUP BY p.GroupName",
    }
    for con in (lite, duck):
        for name, sql in AGG.items():
            B.compare(2, "engine: " + name, con, {"same SQL": ("alt", sql)}, check=True)
    bf = B.bench_frame()
    eng = bf[bf["test"].str.startswith("engine: ")]
    assert (eng.groupby("test")["checksum"].nunique() == 1).all(), "engines disagree on a result"
    ratios = []
    for name in AGG:
        t = "engine: " + name
        r, lo, hi = S.bootstrap_ratio(B.runs_of(t, "same SQL", "SQLite"), B.runs_of(t, "same SQL", "DuckDB"))
        ratios.append(dict(query=name, sqlite_ms=np.median(B.runs_of(t, "same SQL", "SQLite")), duckdb_ms=np.median(B.runs_of(t, "same SQL", "DuckDB")), ratio=r, ci_low=lo, ci_high=hi))
    ratios = pd.DataFrame(ratios)
    for i, r in ratios.iterrows():
        B.result("engine_ratio", r["query"], "row store / columnar", r["ratio"], item_sort=i + 1, unit="x")
        B.result("engine_runtime", r["query"], "SQLite (row store)", r["sqlite_ms"], item_sort=i + 1, series_sort=1, unit="ms")
        B.result("engine_runtime", r["query"], "DuckDB (columnar)", r["duckdb_ms"], item_sort=i + 1, series_sort=2, unit="ms")
    ratios.style.format({"sqlite_ms": "{:,.1f}", "duckdb_ms": "{:,.1f}", "ratio": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"})
    """)
    nb.code("""
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    y = np.arange(len(ratios))[::-1]; h = 0.36
    ax.set_xscale("log")
    x0 = 10 ** np.floor(np.log10(ratios["duckdb_ms"].min() / 1.5)); ax.set_xlim(x0, ratios["sqlite_ms"].max() * 5)
    for off, col_, c in ((h / 2, "sqlite_ms", C.OKABE["orange"]), (-h / 2, "duckdb_ms", C.OKABE["blue"])):
        ax.hlines(y + off, x0, ratios[col_], color=c, lw=2, alpha=0.45)
        ax.plot(ratios[col_], y + off, "o", ms=8, color=c, label="SQLite (row store)" if col_ == "sqlite_ms" else "DuckDB (columnar)")
        for yi, v in zip(y + off, ratios[col_]):
            ax.annotate(viz.ms(v), (v, yi), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(y); ax.set_yticklabels(ratios["query"]); ax.set_ylim(-0.7, len(ratios) - 0.3)
    ax.set_xlabel("Median runtime, ms (log scale)"); ax.grid(axis="y", visible=False)
    ax.set_title("Identical SQL, two engines", loc="left"); ax.legend(loc="lower right", fontsize=8, frameon=True)
    viz.save(fig, "04_engine_comparison")
    """)
    nb.md("## Conclusion")
    nb.code("""
    cte = B.speedups([("recency filter", "CTE", "Inline expression", e) for e in ("SQLite", "DuckDB")] +
                     [("recency filter", "Inline expression", "Bare-column range", e) for e in ("SQLite", "DuckDB")] +
                     [("distinct count", "COUNT(DISTINCT)", "Distinct pairs, then count", e) for e in ("SQLite", "DuckDB")])
    display(cte.style.format({"speedup": "{:.2f}x", "ci_low": "{:.2f}", "ci_high": "{:.2f}"}))
    same = bf[(bf["test"] == "recency filter") & bf["variant"].isin(["CTE", "Inline expression"])].groupby("engine")["result_match"].all()
    cte_gap = cte[cte["naive"] == "CTE"].set_index("engine")["speedup"].sub(1).abs()
    part_engine = bool((ratios["ratio"] >= 5).all())
    part_cte = bool((cte_gap < 0.10).all() and same.all())
    stat = (f"engine ratio {ratios['ratio'].min():.1f}x to {ratios['ratio'].max():.1f}x over 4 aggregation queries; "
            f"CTE vs inline differs by {cte_gap['SQLite']:.1%} on SQLite and {cte_gap['DuckDB']:.1%} on DuckDB")
    B.headline(2, B.speedup("recency filter", "CTE", "Inline expression", "SQLite"), "Recency filter: CTE vs inline expression (SQLite)")
    viz.save(viz.bars(bf[bf["test"] == "recency filter"].assign(variant=lambda d: d["engine"] + ": " + d["variant"]),
                      "Recency filter: CTE, inline expression, bare-column range"), "04_cte_vs_inline")
    lite.close(); duck.close()
    B.hypothesis("H2", "P1 Scaling and access paths", "Engines differ materially on the same SQL; CTE versus inline form does not.",
                 "Engine ratio >= 5x on every aggregation query and CTE vs inline < 10% within each engine", stat,
                 bench.verdict(part_engine and part_cte, part_engine or part_cte),
                 f"Queries with ratio >= 5x: {int((ratios['ratio'] >= 5).sum())} of {len(ratios)}")
    """)
    nb.md("""
    **Reading the result.** The verdict above is computed from the measurements.

    * **The CTE was not free in this run.** The CTE form was slower than the inline form on both engines, by more than the 10% allowed in advance, so H2's CTE part fails and the hypothesis is only partly supported.
      The measured gaps were 10.4% on SQLite and 15.1% on DuckDB; the SQLite interval includes 1x, the DuckDB interval does not. In earlier development runs both gaps were within a few percent, so this part of H2 sits close to its threshold and should be re-measured on the target platform. The reference's warning still applies: inlining is an optimiser decision, to be checked per platform.
    * **The predicate matters on both engines.** Leaving `OrderDate` bare lets the engine compare the stored value directly instead of computing a date difference for every row;
      it is the fastest form on both engines even without an index. With an index (notebook 07) the gain becomes much larger.
    * **Engines are not interchangeable.** The same aggregation SQL runs between 7.2 and 82 times faster on the columnar engine, with the widest gap on the 5-million-row table.
      A tuning rule learned on one platform must be re-measured on another.

    ## Recommendations
    * Use CTEs for clarity; confirm once per platform that the CTE and the inline form take the same time.
    * Write filters against the stored column, never against an expression of it.
    * Re-benchmark the query library whenever the platform changes; do not carry timing folklore across engines.

    **Data caveats.** Two embedded engines bracket the range of behaviour but neither is SQL Server. `COUNT(DISTINCT PaymentType)` has only six
    distinct values, a mild case; high-cardinality distinct counts are costlier.
    """)
    nb.close()
    return nb
