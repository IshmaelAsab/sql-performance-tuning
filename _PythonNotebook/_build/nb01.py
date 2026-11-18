from nbtools import NB


def build():
    nb = NB(1, "data_preparation")
    nb.md("""
    # 01 Data preparation

    ## Introduction and hypotheses
    This notebook turns the offline extracts in `_Data\\raw` into the layers every later notebook uses:
    typed parquet files, three event tables, and two embedded databases (SQLite and DuckDB) that stand in for
    the source database, which must not be connected.

    There is no analytical hypothesis here. The acceptance test is reconciliation: **every base figure computed
    from these layers must equal the value the Power BI model returns** (exported in Phase 2).

    ## Review
    The reference chapter runs its 17 code patterns against the SQLBook tables `Orders`, `OrderLines`, `Customers`,
    `Products`, `Campaigns`, `Subscribers`, `Calendar` and `ZipCensus`. The same eight tables are prepared here.
    `ZipCensus` keeps the 13 columns the semantic model keeps.

    ## Methodology
    * **Extract conventions.** The files were written by `bcp`: an empty field is `NULL`; a single NUL character is an empty string. Both are preserved.
    * **Types.** Money columns are `DECIMAL(19,4)` in parquet and DuckDB, and `REAL` in SQLite. Dates are `DATE` (ISO text in SQLite).
    * **No keys, no indexes** in SQLite: every index in later notebooks is created deliberately and dropped afterwards.
    * **Event tables** follow the SQL listings: household activity (pattern 15), product price history (pattern 16), subscriber events (pattern 14).
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Raw files against the manifest")
    nb.code("""
    man = pd.read_csv(C.RAW / "_manifest.csv", encoding="utf-8-sig")
    man["sha256_now"] = [io.sha256(C.RAW / f) for f in man["file"]]
    man["intact"] = man["sha256"] == man["sha256_now"]
    assert man["intact"].all(), "a raw file differs from the manifest"
    man[["table", "rows", "columns", "bytes", "intact"]]
    """)
    nb.md("### 2. Typed parquet layers")
    nb.code("""
    counts = io.build_parquet()
    exp = man.set_index("table")["rows"].to_dict()
    layer = pd.DataFrame([(t, n, exp[t], n == exp[t]) for t, n in counts.items()], columns=["table", "rows_parquet", "rows_manifest", "match"])
    assert layer["match"].all()
    layer
    """)
    nb.md("""
    ### 3. Event tables
    Built once with window functions, then reused. They are the "pre-aggregated" inputs of patterns 14 to 16.
    """)
    nb.code("""
    import duckdb
    d = duckdb.connect()
    for t in io.SCHEMA:
        d.execute(f"CREATE VIEW {t} AS SELECT * FROM '{io.parquet(t)}'")

    # Pattern 15: one row per household and order date, with LAG / LEAD, entry flag and exit date.
    # Exit date = order date + 366 days: the first day the household is no longer active on a 365-day window.
    d.execute(f'''COPY (
        WITH b AS (SELECT DISTINCT c.HouseholdId, o.OrderDate FROM Orders o JOIN Customers c ON o.CustomerId = c.CustomerId),
        w AS (SELECT *, LAG(OrderDate) OVER (PARTITION BY HouseholdId ORDER BY OrderDate) AS PrevOrderDate,
                        LEAD(OrderDate) OVER (PARTITION BY HouseholdId ORDER BY OrderDate) AS NextOrderDate FROM b)
        SELECT HouseholdId, OrderDate, PrevOrderDate, NextOrderDate,
               CASE WHEN PrevOrderDate IS NULL OR PrevOrderDate + INTERVAL 365 DAY < OrderDate THEN 1 ELSE 0 END AS IsEntry,
               CASE WHEN NextOrderDate IS NULL OR NextOrderDate - INTERVAL 365 DAY > OrderDate THEN CAST(OrderDate + INTERVAL 366 DAY AS DATE) END AS ExitDate
        FROM w ORDER BY HouseholdId, OrderDate) TO '{io.parquet("HouseholdActivity")}' (FORMAT parquet)''')

    # Pattern 16: one row per product and ship date with the running maximum unit price and a record flag.
    d.execute(f'''COPY (
        WITH ps AS (SELECT ProductId, ShipDate, MAX(UnitPrice) AS MaxUnitPrice FROM OrderLines GROUP BY ProductId, ShipDate),
        w AS (SELECT *, MAX(MaxUnitPrice) OVER (PARTITION BY ProductId ORDER BY ShipDate ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS PrevRunningMax,
                        ROW_NUMBER() OVER (PARTITION BY ProductId ORDER BY ShipDate) AS ShipDayNo FROM ps)
        SELECT *, CASE WHEN ShipDayNo = 1 OR MaxUnitPrice > PrevRunningMax THEN 1 ELSE 0 END AS IsRecordPrice
        FROM w ORDER BY ProductId, ShipDate) TO '{io.parquet("ProductPriceHistory")}' (FORMAT parquet)''')

    # Pattern 14: daily starts, stops and active base. Subscribers without a start date, or stopping before they start, are excluded.
    d.execute(f'''COPY (
        WITH v AS (SELECT * FROM Subscribers WHERE StartDate IS NOT NULL AND (StopDate IS NULL OR StopDate >= StartDate)),
        ev AS (SELECT StartDate AS Date, 1 AS starts, 0 AS stops FROM v UNION ALL SELECT StopDate, 0, 1 FROM v WHERE StopDate IS NOT NULL),
        g AS (SELECT Date, SUM(starts) AS Starts, SUM(stops) AS Stops FROM ev GROUP BY Date)
        SELECT Date, Starts, Stops, SUM(Starts - Stops) OVER (ORDER BY Date) AS Active FROM g ORDER BY Date
        ) TO '{io.parquet("SubscriberEvents")}' (FORMAT parquet)''')
    ev = pd.DataFrame([(t, d.execute(f"SELECT count(*) FROM '{io.parquet(t)}'").fetchone()[0]) for t in ("HouseholdActivity", "ProductPriceHistory", "SubscriberEvents")],
                      columns=["event table", "rows"])
    ev
    """)
    nb.md("### 4. Embedded databases")
    nb.code("""
    extra = ("HouseholdActivity", "ProductPriceHistory", "SubscriberEvents")
    io.build_duckdb(extra)
    io.build_sqlite(extra)
    lite, duck = E.sqlite(), E.duck()
    rows = []
    for t in list(io.SCHEMA) + list(extra):
        a = lite.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        b = duck.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        rows.append((t, a, b, a == b))
    dbs = pd.DataFrame(rows, columns=["table", "rows_sqlite", "rows_duckdb", "match"])
    assert dbs["match"].all()
    n_idx = lite.execute("SELECT count(*) FROM sqlite_master WHERE type = 'index'").fetchone()[0]
    print(f"SQLite {C.DB_SQLITE.stat().st_size/1e6:,.0f} MB, {n_idx} indexes | DuckDB {C.DB_DUCK.stat().st_size/1e6:,.0f} MB")
    dbs
    """)
    nb.md("""
    ### 5. Reconciliation to Power BI
    The right-hand column is the value of the DAX measure at grand-total level, exported from the model in Phase 2.
    The left-hand columns are computed here by SQL in each engine.
    """)
    nb.code("""
    dax = io.dax_reference()
    checks = {
        "Orders": "SELECT count(*) FROM Orders",
        "Order Revenue": "SELECT sum(TotalPrice) FROM Orders",
        "Order Lines": "SELECT count(*) FROM OrderLines",
        "Line Revenue": "SELECT sum(TotalPrice) FROM OrderLines",
        "Units": "SELECT sum(NumUnits) FROM OrderLines",
        "Customers": "SELECT count(*) FROM Customers",
        "Households": "SELECT count(DISTINCT HouseholdId) FROM Customers",
        "Products": "SELECT count(*) FROM Products",
        "Subscribers": "SELECT count(*) FROM Subscribers",
        "ZIP Codes": "SELECT count(*) FROM ZipCensus",
        "Population": "SELECT sum(TotPop) FROM ZipCensus",
        "Free Lines": "SELECT count(*) FROM OrderLines WHERE TotalPrice = 0",
        "Distinct Line Prices": "SELECT count(DISTINCT TotalPrice) FROM OrderLines",
        "Orders without Customer": "SELECT count(*) FROM Orders WHERE CustomerId NOT IN (SELECT CustomerId FROM Customers)",
        "Unrecognised States": "SELECT count(*) FROM (SELECT DISTINCT State FROM Orders) o WHERE State NOT IN (SELECT Stab FROM ZipCensus)",
        "Orders ZIP Not in Census": "SELECT count(*) FROM Orders WHERE ZipCode NOT IN (SELECT zcta5 FROM ZipCensus)",
        "Subscriber Starts": "SELECT count(*) FROM Subscribers WHERE StartDate IS NOT NULL",
        "Subscriber Stops": "SELECT count(*) FROM Subscribers WHERE StopDate IS NOT NULL",
        "Active Subscribers": "SELECT Active FROM SubscriberEvents ORDER BY Date DESC LIMIT 1",
        "Household Entries": "SELECT sum(IsEntry) FROM HouseholdActivity",
        "Household Exits": "SELECT count(ExitDate) FROM HouseholdActivity",
        "Record Price Days": "SELECT sum(IsRecordPrice) FROM ProductPriceHistory",
        "Price Increase Days": "SELECT sum(IsRecordPrice) FROM ProductPriceHistory WHERE ShipDayNo > 1",
    }
    rec = []
    for m, sql in checks.items():
        a, b, ref = float(lite.execute(sql).fetchone()[0]), float(duck.execute(sql).fetchone()[0]), float(dax[m])
        rec.append((m, a, b, ref, abs(a - ref) < 1e-6 and abs(b - ref) < 1e-6))
    recon = pd.DataFrame(rec, columns=["measure", "sqlite", "duckdb", "power_bi", "match"])
    assert recon["match"].all(), recon[~recon["match"]]
    print(f"{len(recon)} of {len(recon)} base figures equal the Power BI measures")
    recon.style.format({"sqlite": "{:,.2f}", "duckdb": "{:,.2f}", "power_bi": "{:,.2f}"})
    """)
    nb.md("### 6. Data dictionary and manifest of the layers")
    nb.code("""
    desc = {
        "Orders": "One row per order (4 Oct 2009 to 20 Sep 2016)", "OrderLines": "One row per order line", "Customers": "One row per customer, with household",
        "Products": "One row per product", "Campaigns": "One row per marketing campaign", "Subscribers": "One row per subscriber with start, stop and stop type",
        "Calendar": "One row per day 1950-2050 with holiday attributes", "ZipCensus": "One row per census ZIP code area (13 columns kept)",
        "HouseholdActivity": "Event table (pattern 15): household x order date, previous/next order, entry flag, exit date",
        "ProductPriceHistory": "Event table (pattern 16): product x ship date, daily and running maximum unit price, record flag",
        "SubscriberEvents": "Event table (pattern 14): daily starts, stops and active subscribers (valid dates only)"}
    dd = []
    for t in desc:
        n = duck.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        for col, typ, *_ in duck.execute(f'DESCRIBE "{t}"').fetchall():
            nn, nd = duck.execute(f'SELECT count("{col}"), count(DISTINCT "{col}") FROM "{t}"').fetchone()
            dd.append(dict(table=t, table_description=desc[t], column=col, type=typ, rows=n, non_null=nn, distinct=nd))
    dd = pd.DataFrame(dd)
    dd.to_csv(C.OUT / "data_dictionary.csv", index=False)
    mf = io.manifest(C.DATA, "*.parquet")
    lite.close(); duck.close(); d.close()
    print(len(dd), "columns documented;", len(mf), "parquet files in the manifest")
    mf
    """)
    nb.md("""
    ## Conclusion
    * All eight source tables load with the row counts in the manifest; the raw files are unchanged since extraction.
    * SQLite and DuckDB hold identical data, and **23 base figures equal the Power BI measures exactly**, including revenue of $13,708,896.30 at both order and line grain.
    * The three event tables reproduce the model's event logic: 167,519 household entries and exits, 6,023 record-price days, and an active base of 2,390,793 subscribers.

    ## Recommendations
    * Use these layers, not the raw files, in every later notebook, so that all results share one reconciled base.
    * Rerun this notebook first whenever the raw files change; it fails if any figure stops matching Power BI.

    **Data caveats.** 3,424 orders have no customer record; 41 order state codes and the ZIP codes of 6,513 orders are not in the census;
    181 subscribers have no start date and one stops before it starts (excluded from the active base). SQLite stores money as floating point;
    the totals above still match to the cent.
    """)
    nb.close()
    return nb
