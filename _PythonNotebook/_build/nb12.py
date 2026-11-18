from nbtools import NB


def build():
    nb = NB(12, "active_base_events")
    nb.md("""
    # 12 Active subscribers and active households (code patterns 14 and 15)

    ## Introduction and hypotheses
    **Business questions.** How many subscribers are active on each day? How many households have ordered in the last 365 days?

    | ID | Hypothesis | Decision rule (fixed before the analysis) |
    |---|---|---|
    | H10 | Event-based window logic beats calendar-driven correlated counting for active bases. | For active subscribers (5.07 million rows) and active households, on a 7-day reporting window (subscribers: 1-7 Jan 2006 as in the reference; households: 1-7 Dec 2014, a week with a full year of history; the first week of the data, 4-10 Oct 2009, is reported for information): **Supported** if the event method returns the same daily counts as the calendar method **and** is at least 10x faster, for both questions on both engines. Partly supported if this holds for some of the four combinations. |

    ## Review
    * **Pattern 14.** The calendar method asks, for every day, "how many subscribers started on or before this day and have not stopped?", rescanning the subscriber table per day.
      The event method turns each start into +1 and each stop into -1, sums by date, and takes a running total: one pass, whatever the number of days.
    * **Pattern 15.** A household is active for 365 days after an order. The calendar method counts distinct households per day over a date-range join. The event method uses `LAG` and `LEAD` to find where a household's
      active spell begins and ends, then applies the same running total.

    ## Methodology
    * **Engines:** SQLite and DuckDB. The calendar method is timed for 3, 7 and 14 reporting days to show how its cost grows; the event method's cost depends little on the number of days.
    * **Three event variants:** the query as printed in the reference; a corrected query where needed; and a read from the pre-aggregated event table built in notebook 01.
    * **Equivalence** is checked on the reporting window and, for the whole history, day by day in DuckDB.
    * Daily counts are reconciled to the Power BI measures `Active Subscribers` and `Active Households` (reference case G04).
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Active subscribers by day (pattern 14)")
    nb.code("""
    import json
    lite, duck = E.sqlite(), E.duck()
    E.drop_indexes(lite)
    def cal_sub(d1, d2):
        return f'''SELECT c.Date, (SELECT COUNT(*) FROM Subscribers s WHERE StartDate <= c.Date AND (StopDate > c.Date OR StopDate IS NULL)) AS NumActives
                   FROM Calendar c WHERE c.Date BETWEEN '{d1}' AND '{d2}' '''
    def ev_sub(d1, d2, stop_expr="COALESCE(StopDate, '2006-12-31')", where=""):
        return f'''SELECT s.* FROM (SELECT s.Date, SUM(SUM(inc)) OVER (ORDER BY s.Date) AS NumActives
                   FROM (SELECT StartDate AS Date, 1 AS inc FROM Subscribers {where} UNION ALL SELECT {stop_expr}, -1 AS inc FROM Subscribers {where}) s
                   GROUP BY s.Date) s WHERE s.Date BETWEEN '{d1}' AND '{d2}' '''
    def pre_sub(d1, d2):
        return f"SELECT Date, Active AS NumActives FROM SubscriberEvents WHERE Date BETWEEN '{d1}' AND '{d2}'"
    W7 = ("2006-01-01", "2006-01-07")
    VALID = "WHERE StartDate IS NOT NULL AND (StopDate IS NULL OR StopDate >= StartDate)"
    for con in (lite, duck):
        display(B.compare(14, "active subscribers, 7 days", con, {
            "Calendar method (one count per day)": ("naive", cal_sub(*W7)),
            "Event method (as printed)": ("alt", ev_sub(*W7)),
            "Event method (valid dates only)": ("alt", ev_sub(*W7, where=VALID)),
            "Pre-aggregated event table": ("tuned", pre_sub(*W7))}, n_rows=5068035))
    """)
    nb.md("""
    The equivalence column shows whether each event variant returns the calendar method's daily counts. The check below explains any difference
    and reconciles to Power BI.
    """)
    nb.code("""
    daily = duck.execute(cal_sub(*W7) + " ORDER BY 1").df().rename(columns={"NumActives": "calendar"})
    daily["event_as_printed"] = duck.execute(ev_sub(*W7) + " ORDER BY 1").df()["NumActives"].astype(int).to_numpy()
    daily["event_valid_only"] = duck.execute(ev_sub(*W7, where=VALID) + " ORDER BY 1").df()["NumActives"].astype(int).to_numpy()
    ref = json.loads((C.DAX_REF / "G04_date.json").read_text(encoding="utf-8"))
    pb = {r[0][:10]: r for r in ref["rows"]}
    ia, ih = ref["columns"].index("[@Active Subscribers]"), ref["columns"].index("[@Active Households]")
    daily["power_bi"] = [int(pb[str(d)[:10]][ia]) for d in daily["Date"]]
    odd = duck.execute("SELECT count(*) FILTER (WHERE StartDate IS NULL), count(*) FILTER (WHERE StopDate < StartDate), count(*) FILTER (WHERE StartDate IS NULL AND StopDate <= DATE '2006-01-01') FROM Subscribers").fetchone()
    assert (daily["calendar"] == daily["power_bi"]).all() and (daily["event_valid_only"] == daily["power_bi"]).all()
    print(f"subscribers with no start date: {odd[0]}; stopping before they start: {odd[1]}; no start date and already stopped by 1 Jan 2006: {odd[2]}")
    print("difference, event method as printed minus calendar method:", sorted(set((daily["event_as_printed"] - daily["calendar"]).tolist())))
    daily
    """)
    nb.code("""
    grow = []
    for days, (d1, d2) in {3: ("2006-01-01", "2006-01-03"), 14: ("2006-01-01", "2006-01-14")}.items():
        for con in (lite, duck):
            B.compare(14, f"active subscribers, {days} days", con, {"Calendar method (one count per day)": ("naive", cal_sub(d1, d2)),
                                                                   "Event method (valid dates only)": ("tuned", ev_sub(d1, d2, where=VALID))}, n_rows=5068035, check=False)
    for days in (3, 7, 14):
        for e in ("SQLite", "DuckDB"):
            t = f"active subscribers, {days} days"
            grow.append(dict(days=days, engine=e, calendar_ms=np.median(B.runs_of(t, "Calendar method (one count per day)", e)), event_ms=np.median(B.runs_of(t, "Event method (valid dates only)", e))))
    grow = pd.DataFrame(grow); grow["speedup"] = grow["calendar_ms"] / grow["event_ms"]
    for i, r in grow.iterrows():
        B.result("active_method_scaling", int(r["days"]), f"{r['engine']}: calendar method", r["calendar_ms"], item_sort=int(r["days"]), series_sort=1 if r["engine"] == "SQLite" else 3, unit="ms")
        B.result("active_method_scaling", int(r["days"]), f"{r['engine']}: event method", r["event_ms"], item_sort=int(r["days"]), series_sort=2 if r["engine"] == "SQLite" else 4, unit="ms")
    ser = {}
    for e in ("SQLite", "DuckDB"):
        g = grow[grow["engine"] == e]
        ser[f"{e}: calendar method"] = (g["days"].to_numpy(), g["calendar_ms"].to_numpy()); ser[f"{e}: event method"] = (g["days"].to_numpy(), g["event_ms"].to_numpy())
    viz.save(viz.lines(ser, "Calendar method cost grows with each day; event method barely does", "Reporting days requested", "Median runtime, ms (log scale)", logy=True,
                       styles={"SQLite: calendar method": {"color": C.OKABE["orange"]}, "SQLite: event method": {"color": C.OKABE["blue"]},
                               "DuckDB: calendar method": {"color": C.OKABE["orange"], "ls": "--"}, "DuckDB: event method": {"color": C.OKABE["blue"], "ls": "--"}}), "12_active_subscribers_scaling")
    grow.style.format({"calendar_ms": "{:,.0f}", "event_ms": "{:,.0f}", "speedup": "{:,.1f}x"})
    """)
    nb.md("### 2. The subscriber base over time (business output)")
    nb.code("""
    ev = io.table("SubscriberEvents"); ev["Date"] = pd.to_datetime(ev["Date"])
    m = ev.set_index("Date").resample("MS").agg(Starts=("Starts", "sum"), Stops=("Stops", "sum"), Active=("Active", "last")).dropna().loc["2000-01-01":]
    m["Net"] = m["Starts"] - m["Stops"]
    for i, (d, r) in enumerate(m.iterrows()):
        for j, s in enumerate(["Active", "Starts", "Stops", "Net"]):
            B.result("subscriber_base_monthly", d.strftime("%Y-%m"), s, r[s], item_sort=i + 1, series_sort=j + 1, unit="subscribers")
    viz.save(viz.lines({"Active subscribers": (m.index, m["Active"] / 1e6)}, "Active subscriber base at month end", "Month", "Active subscribers (millions)", markers=False), "12_active_subscribers")
    y = m.loc["2004-01-01":]
    viz.save(viz.lines({"Starts": (y.index, y["Starts"] / 1000), "Stops": (y.index, y["Stops"] / 1000)}, "Monthly starts and stops: the base shrinks when stops lead", "Month", "Subscribers per month (thousands)", markers=False,
                       styles={"Starts": {"color": C.OKABE["sky"]}, "Stops": {"color": C.OKABE["purple"]}}), "12_starts_vs_stops")
    peak = m["Active"].idxmax()
    print(f"peak base {m['Active'].max():,.0f} in {peak:%b %Y}; latest {m['Active'].iloc[-1]:,.0f} ({m['Active'].iloc[-1] / m['Active'].max() - 1:+.1%} from peak)")
    first_neg = y[y["Net"] < 0].index.min()
    print(f"first month from 2004 with more stops than starts: {first_neg:%b %Y}; months with net loss since: {int((y.loc[first_neg:, 'Net'] < 0).sum())} of {len(y.loc[first_neg:])}")
    """)
    nb.code("""
    # Simple anomaly scan on daily net change (robust z-score against a centred 29-day median); priority-3 technique T28
    d = ev.set_index("Date").loc["2004-01-01":"2006-12-28", ["Starts", "Stops"]].asfreq("D").fillna(0)
    d["Net"] = d["Starts"] - d["Stops"]
    med = d["Net"].rolling(29, center=True, min_periods=15).median()
    mad = (d["Net"] - med).abs().rolling(29, center=True, min_periods=15).median()
    d["robust_z"] = 0.6745 * (d["Net"] - med) / mad.replace(0, np.nan)
    an = d[d["robust_z"].abs() > 6].sort_values("robust_z")
    for i, (dt_, r) in enumerate(an.iterrows()):
        B.result("subscriber_anomalies", dt_.strftime("%Y-%m-%d"), "net change", r["Net"], item_sort=i + 1, unit="subscribers")
    print(f"{len(an)} days of {len(d)} with a net change more than 6 robust standard deviations from the local median")
    pd.concat([an.head(5), an.tail(5)])[["Starts", "Stops", "Net", "robust_z"]].style.format("{:,.0f}", subset=["Starts", "Stops", "Net"]).format("{:+.1f}", subset=["robust_z"])
    """)
    nb.md("### 3. Active households on a rolling 365-day window (pattern 15)")
    nb.code("""
    def cal_hh(X, d1, d2):
        return f'''SELECT d.Date, (SELECT COUNT(DISTINCT c.HouseholdId) FROM Orders o JOIN Customers c ON o.CustomerId = c.CustomerId
                   WHERE d.Date BETWEEN o.OrderDate AND {X.add_days("o.OrderDate", 365)}) AS NumActives FROM Calendar d WHERE d.Date BETWEEN '{d1}' AND '{d2}' '''
    def ev_hh(X, d1, d2, exit_days=365):
        return f'''WITH oc AS (SELECT o.OrderDate, c.HouseholdId, LAG(o.OrderDate) OVER (PARTITION BY c.HouseholdId ORDER BY o.OrderDate) AS prev_OrderDate,
                          LEAD(o.OrderDate) OVER (PARTITION BY c.HouseholdId ORDER BY o.OrderDate) AS next_OrderDate
                   FROM Orders o JOIN Customers c ON o.CustomerId = c.CustomerId),
        changes AS (SELECT oc.OrderDate AS thedate, 1 AS inc FROM oc WHERE prev_OrderDate IS NULL OR {X.add_days("prev_OrderDate", 365)} < oc.OrderDate
                    UNION ALL SELECT {X.add_days("oc.OrderDate", exit_days)} AS thedate, -1 AS inc FROM oc WHERE next_OrderDate IS NULL OR {X.add_days("next_OrderDate", -365)} > oc.OrderDate),
        totals AS (SELECT thedate, SUM(SUM(inc)) OVER (ORDER BY thedate) AS NumActives FROM changes GROUP BY thedate)
        SELECT * FROM totals WHERE thedate BETWEEN '{d1}' AND '{d2}' '''
    def pre_hh(d1, d2):
        return f'''SELECT thedate, NumActives FROM (SELECT thedate, SUM(SUM(inc)) OVER (ORDER BY thedate) AS NumActives
                   FROM (SELECT OrderDate AS thedate, 1 AS inc FROM HouseholdActivity WHERE IsEntry = 1 UNION ALL SELECT ExitDate, -1 FROM HouseholdActivity WHERE ExitDate IS NOT NULL) e
                   GROUP BY thedate) t WHERE thedate BETWEEN '{d1}' AND '{d2}' '''
    WEEKS = {"first week (Oct 2009)": ("2009-10-04", "2009-10-10"), "a later week (Dec 2014)": ("2014-12-01", "2014-12-07")}
    E.create_index(lite, "ix_cust_id", "Customers", "CustomerId, HouseholdId")
    for label, (d1, d2) in WEEKS.items():
        for con in (lite, duck):
            X = E.Dialect(con)
            display(B.compare(15, f"active households, {label}", con, {
                "Calendar method (distinct count per day)": ("naive", cal_hh(X, d1, d2)),
                "Event query as printed (exit day 365)": ("alt", ev_hh(X, d1, d2, 365)),
                "Event query corrected (exit day 366)": ("alt", ev_hh(X, d1, d2, 366)),
                "Pre-aggregated event table": ("tuned", pre_hh(d1, d2))}))
    E.drop_indexes(lite)
    """)
    nb.code("""
    # Whole history, day by day, in DuckDB: where do the event methods agree with the calendar method?
    X = E.Dialect(duck)
    hist = duck.execute(f'''WITH cal AS (SELECT Date FROM Calendar WHERE Date BETWEEN '2009-10-04' AND '2016-09-20'),
        truth AS (SELECT cal.Date, COUNT(DISTINCT c.HouseholdId) AS n FROM cal JOIN Orders o ON cal.Date BETWEEN o.OrderDate AND o.OrderDate + INTERVAL 365 DAY JOIN Customers c ON o.CustomerId = c.CustomerId GROUP BY cal.Date),
        ev AS (SELECT thedate, SUM(SUM(inc)) OVER (ORDER BY thedate) AS n365, SUM(SUM(inc366)) OVER (ORDER BY thedate) AS n366 FROM (
                 SELECT OrderDate AS thedate, 1 AS inc, 1 AS inc366 FROM HouseholdActivity WHERE IsEntry = 1
                 UNION ALL SELECT ExitDate - INTERVAL 1 DAY, -1, 0 FROM HouseholdActivity WHERE ExitDate IS NOT NULL
                 UNION ALL SELECT ExitDate, 0, -1 FROM HouseholdActivity WHERE ExitDate IS NOT NULL) e GROUP BY thedate)
        SELECT t.Date, t.n AS calendar, (SELECT n365 FROM ev WHERE thedate <= t.Date ORDER BY thedate DESC LIMIT 1) AS event_printed,
               (SELECT n366 FROM ev WHERE thedate <= t.Date ORDER BY thedate DESC LIMIT 1) AS event_corrected FROM truth t ORDER BY t.Date''').df()
    hist[["calendar", "event_printed", "event_corrected"]] = hist[["calendar", "event_printed", "event_corrected"]].astype(int)
    d_print = int((hist["event_printed"] != hist["calendar"]).sum()); d_corr = int((hist["event_corrected"] != hist["calendar"]).sum())
    wk = hist[hist["Date"].astype(str).str[:10].isin(pb)].copy()
    wk["power_bi"] = [int(pb[str(x)[:10]][ih]) for x in wk["Date"]]
    assert (wk["calendar"] == wk["power_bi"]).all() and d_corr == 0
    print(f"{len(hist):,} days: event method as printed differs from the calendar method on {d_print:,} days (largest gap {int((hist['calendar'] - hist['event_printed']).abs().max())} households); corrected event method differs on {d_corr} days")
    print(f"Power BI 'Active Households' equals the calendar method on all {len(wk)} reference days")
    hist["Date"] = pd.to_datetime(hist["Date"])
    mh = hist.set_index("Date")["calendar"].resample("MS").last()
    mo = io.table("Orders").assign(OrderDate=lambda t: pd.to_datetime(t["OrderDate"])).set_index("OrderDate").resample("MS").size()
    for i, (dt_, v) in enumerate(mh.items()):
        B.result("active_households_monthly", dt_.strftime("%Y-%m"), "Active households (365 days)", v, item_sort=i + 1, series_sort=1, unit="households")
        B.result("active_households_monthly", dt_.strftime("%Y-%m"), "Orders in month", mo.get(dt_, 0), item_sort=i + 1, series_sort=2, unit="orders")
    viz.save(viz.lines({"Active households": (hist["Date"], hist["calendar"] / 1000)}, "Households with an order in the previous 365 days", "Day", "Active households (thousands)", markers=False), "12_active_households")
    print(f"peak {hist['calendar'].max():,} households on {hist.loc[hist['calendar'].idxmax(), 'Date']:%d %b %Y}; latest {hist['calendar'].iloc[-1]:,}")
    """)
    nb.md("## Conclusion")
    nb.code("""
    bf = B.bench_frame()
    combos = []
    for e in ("SQLite", "DuckDB"):
        s = B.speedup("active subscribers, 7 days", "Calendar method (one count per day)", "Event method (valid dates only)", e)
        same = bool(bf[(bf["test"] == "active subscribers, 7 days") & (bf["engine"] == e) & (bf["variant"] == "Event method (valid dates only)")]["result_match"].iloc[0])
        combos.append(dict(question="subscribers", **s, same_counts=same))
        t = "active households, a later week (Dec 2014)"
        s = B.speedup(t, "Calendar method (distinct count per day)", "Event query corrected (exit day 366)", e)
        same = bool(bf[(bf["test"] == t) & (bf["engine"] == e) & (bf["variant"] == "Event query corrected (exit day 366)")]["result_match"].iloc[0])
        combos.append(dict(question="households", **s, same_counts=same))
    combos = pd.DataFrame(combos)
    ok = (combos["speedup"] >= 10) & combos["same_counts"]
    for i, r in combos.iterrows():
        B.result("active_base_speedup", r["question"], r["engine"], r["speedup"], item_sort=1 if r["question"] == "subscribers" else 2, series_sort=1 if r["engine"] == "SQLite" else 2, unit="x")
    display(combos[["question", "engine", "speedup", "ci_low", "ci_high", "same_counts"]].style.format({"speedup": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"}))
    B.headline(14, B.speedup("active subscribers, 7 days", "Calendar method (one count per day)", "Pre-aggregated event table", "SQLite"), "Active subscribers for 7 days: calendar method vs pre-aggregated event table (SQLite, 5.07M rows); the event query itself was not faster")
    B.headline(15, B.speedup("active households, a later week (Dec 2014)", "Calendar method (distinct count per day)", "Pre-aggregated event table", "SQLite"), "Active households for 7 days: calendar method vs pre-aggregated event table (SQLite); the event query itself was not faster")
    short = lambda d: d["engine"] + ": " + d["variant"].str.replace(" (one count per day)", "").str.replace(" (distinct count per day)", "")
    viz.save(viz.bars(bf[bf["test"] == "active subscribers, 7 days"].assign(variant=short), "Active subscribers, 7 days: calendar vs event methods"), "12_calendar_vs_event_subscribers")
    viz.save(viz.bars(bf[bf["test"] == "active households, a later week (Dec 2014)"].assign(variant=short), "Active households, 7 days: calendar vs event methods"), "12_calendar_vs_event_households")
    lite.close(); duck.close()
    B.hypothesis("H10", "P4 Window functions and event logic", "Event-based window logic beats calendar-driven correlated counting for active bases.",
                 "Same daily counts and >= 10x faster for subscribers and households on both engines (7-day window)",
                 "; ".join(f"{r.question} on {r.engine}: {r.speedup:,.1f}x" + ("" if r.same_counts else " (counts differ)") for r in combos.itertuples()),
                 bench.verdict(bool(ok.all()), bool(ok.any())),
                 f"Event query as printed: subscribers differ from the calendar method by {sorted(set((daily['event_as_printed'] - daily['calendar']).tolist()))}; households differ on {d_print:,} of {len(hist):,} days")
    """)
    nb.md("""
    **Reading the result.** The verdict is computed above for the four question-engine combinations.

    * **The hypothesis as stated is not supported.** On a 7-day window the event *query* was not ten times faster than the calendar query on either engine, and on the row store it was slower:
      it has a large fixed cost (ten million start and stop events must be grouped and ordered every time), while seven per-day counts over 5 million rows cost less than that.
    * **The cost structures differ exactly as the pattern says.** The calendar method's cost grows with every reporting day; the event method's cost grows far more slowly. The lines cross at about 18 days on the row store (extrapolated; at 14 days the calendar method is still about 20% cheaper)
      and before three days on the columnar engine. For a month or a year of daily values the event method wins on both.
    * **The decisive gain comes from storing the events, not from the query form.** Reading the pre-aggregated subscriber event table returns the same daily counts in about a millisecond, hundreds to thousands of times faster than either query; for households the stored table gains less (a few times), because its running total is still computed at query time.
    * **The printed event queries are not exact.** For subscribers, the printed query subtracts the stops of subscribers who have no start date, so it runs slightly below the calendar method; restricting to valid dates makes it equal to the calendar method and to Power BI.
      For households, the printed query removes a household on day 365, one day early, and differs from the calendar method on most days of the history; moving the exit to day 366 makes it exact on every day.
    * **Business findings:** the subscriber base peaked and has since declined as monthly stops overtook starts; the active household base tracks order volume with a one-year memory.

    ## Recommendations
    * Maintain the event tables (daily starts and stops; household entries and exits) as part of the data load, as this solution does, and report "active on each day" from them.
    * Use the event query form when many days are needed and no event table exists; for a handful of days the calendar form can be the cheaper one.
    * Validate any event rewrite against the calendar formulation on a sample of days before trusting it: both printed rewrites needed a correction.
    * Review the days flagged in the anomaly scan (listed above; they include spikes in both starts and stops) with the business owner; isolated spikes often mark bulk administrative changes, not customer behaviour.

    **Data caveats.** 181 subscribers have no start date and one stops before starting; they are excluded from the active base (and from the Power BI measures). Subscriber data ends on 28 Dec 2006, order data on 20 Sep 2016.
    The anomaly scan is descriptive: it flags days for review and makes no causal claim.
    """)
    nb.close()
    return nb
