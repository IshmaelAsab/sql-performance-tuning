"""Rebuild every table of the semantic model from the offline files in _Data\\raw.

Mirrors the model's load rules:
  * bcp extract conventions: an empty field is SQL NULL (BLANK in the model); a single NUL character is an
    empty string ('' in the model).
  * money columns are Fixed Decimal in the model. They are held here as int64 scaled by 10,000 (4 decimals)
    so that sums are exact.
  * dates are held as numpy datetime64[D]; NaT is BLANK.
  * calculated columns and calculated tables are recomputed with the same rules as their DAX definitions.

Nothing here connects to a database.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv

RAW = Path(__file__).resolve().parent.parent / "_Data" / "raw"
SCALE = 10_000  # fixed decimal scale

STR, INT, DATE, MONEY, DBL = "str", "int", "date", "money", "dbl"

SCHEMA = {
    "Calendar": dict(Date=DATE, ISO=STR, datenum=INT, DOW=STR, DOWint=INT, Year=INT, Month=INT, DOM=INT, MonthAbbr=STR, DOY=INT,
                     Mondays=INT, Tuesdays=INT, Wednesdays=INT, Thursdays=INT, Fridays=INT, Saturdays=INT, Sundays=INT,
                     NumHolidays=INT, HolidayName=STR, HolidayType=STR, hol_National=STR, hol_Minor=STR, hol_Christian=STR,
                     hol_Jewish=STR, hol_Muslim=STR, hol_Chinese=STR, hol_Other=STR),
    "Campaigns": dict(CampaignId=INT, CampaignName=STR, Channel=STR, Discount=INT, FreeShppingFlag=STR),
    "Customers": dict(CustomerId=INT, HouseholdId=INT, Gender=STR, FirstName=STR),
    "OrderLines": dict(OrderLineId=INT, OrderId=INT, ProductId=INT, ShipDate=DATE, BillDate=DATE, UnitPrice=MONEY, NumUnits=INT, TotalPrice=MONEY),
    "Orders": dict(OrderId=INT, CustomerId=INT, CampaignId=INT, OrderDate=DATE, City=STR, State=STR, ZipCode=STR, PaymentType=STR,
                   TotalPrice=MONEY, NumOrderLines=INT, NumUnits=INT),
    "Products": dict(ProductId=INT, Name=STR, GroupCode=STR, GroupName=STR, IsInStock=STR, FullPrice=MONEY),
    "Subscribers": dict(SubscriberId=INT, RatePlan=STR, MonthlyFee=DBL, Market=STR, Channel=STR, StartDate=DATE, StopDate=DATE,
                        StopType=STR, Tenure=INT, IsActive=INT),
    # model keeps 13 of the 666 census columns
    "ZipCensus": dict(state=STR, zcta5=STR, ZIPName=STR, County=STR, Stab=STR, Latitude=DBL, Longitude=DBL, LandSQMI=DBL,
                      TotPop=INT, TotHHs=INT, MedianAge=DBL, MedianHHInc=MONEY, MedianFamInc=MONEY),
}


def _read(table: str) -> pd.DataFrame:
    spec = SCHEMA[table]
    tbl = pacsv.read_csv(
        RAW / f"{table}.tsv",
        parse_options=pacsv.ParseOptions(delimiter="\t", quote_char=False),
        convert_options=pacsv.ConvertOptions(include_columns=list(spec), column_types={c: pa.string() for c in spec},
                                             null_values=[""], strings_can_be_null=True),
        read_options=pacsv.ReadOptions(block_size=64 << 20),
    )
    out = {}
    for col, kind in spec.items():
        s = tbl[col].to_pandas()
        if kind == STR:
            arr = s.to_numpy(dtype=object)
            arr[s.isna().to_numpy()] = None
            arr[(s == "\x00").fillna(False).to_numpy()] = ""        # bcp writes '' as NUL
            out[col] = arr
        elif kind == INT:
            out[col] = pd.to_numeric(s).astype("Int64")
        elif kind == DBL:
            out[col] = pd.to_numeric(s).astype("float64")
        elif kind == MONEY:
            out[col] = (pd.to_numeric(s) * SCALE).round().astype("Int64")
        elif kind == DATE:
            out[col] = pd.to_datetime(s, format="%Y-%m-%d").to_numpy().astype("datetime64[D]")
    return pd.DataFrame(out)


def _price_band(p: np.ndarray):
    """OrderLines[Price Band] and [Price Band Sort]; p is the scaled total price."""
    edges = np.array([0, 10, 25, 50, 100, 200, 500]) * SCALE
    labels = np.array(["Free (0)", "0.01 - 9.99", "10 - 24.99", "25 - 49.99", "50 - 99.99", "100 - 199.99", "200 - 499.99", "500 and over"], dtype=object)
    sort = np.where(p == 0, 1, np.searchsorted(edges, p, side="right") + 1)
    sort = np.where(p == 0, 1, np.minimum(sort, 8))
    # _p = 0 -> 1; _p < 10 -> 2; _p < 25 -> 3; ... ; else 8
    sort = np.select([p == 0, p < 10 * SCALE, p < 25 * SCALE, p < 50 * SCALE, p < 100 * SCALE, p < 200 * SCALE, p < 500 * SCALE], [1, 2, 3, 4, 5, 6, 7], 8)
    return labels[sort - 1], sort


def build() -> dict[str, pd.DataFrame]:
    t = {name: _read(name) for name in SCHEMA}

    # ---------------- Calendar calculated columns
    cal = t["Calendar"]
    d = cal["Date"].to_numpy()
    cal["Year Month"] = pd.to_datetime(d).strftime("%Y-%m").to_numpy(dtype=object)
    is_nat = (cal["HolidayType"].to_numpy() == "national")
    nhd = np.where(is_nat, d, np.datetime64("NaT")).astype("datetime64[D]")
    cal["National Holiday Date"] = nhd
    hol_dates = np.sort(d[is_nat])
    pos = np.searchsorted(hol_dates, d, side="right") - 1          # latest holiday <= date
    mr = np.where(pos >= 0, hol_dates[np.clip(pos, 0, None)], np.datetime64("NaT")).astype("datetime64[D]")
    cal["Most Recent National Holiday Date"] = mr
    name_by_date = dict(zip(d, cal["HolidayName"].to_numpy()))
    cal["Most Recent National Holiday"] = np.array([name_by_date.get(x) if not np.isnat(x) else None for x in mr], dtype=object)
    days = pd.array((d - mr).astype("timedelta64[D]").astype("float64"), dtype="Float64")
    days[np.isnat(mr)] = pd.NA
    cal["Days Since National Holiday"] = days.astype("Int64")

    # ---------------- Orders / OrderLines calculated columns
    o = t["Orders"]
    stabs = set(x for x in t["ZipCensus"]["Stab"].to_numpy() if x is not None)   # strict IN: '' is not BLANK
    o["Is Recognised State"] = np.array(["Yes" if s in stabs else "No" for s in o["State"].to_numpy()], dtype=object)
    ol = t["OrderLines"]
    tp = ol["TotalPrice"].to_numpy(dtype="int64")
    ol["Is Free Line"] = np.where(tp == 0, "Yes", "No").astype(object)
    ol["Price Band"], ol["Price Band Sort"] = _price_band(tp)

    # ---------------- Subscribers calculated column
    s = t["Subscribers"]
    st, sp = s["StartDate"].to_numpy(), s["StopDate"].to_numpy()
    valid = ~np.isnat(st) & (np.isnat(sp) | (sp >= st))
    s["Has Valid Dates"] = np.where(valid, "Yes", "No").astype(object)

    # ---------------- helper tables
    t["_Measures"] = pd.DataFrame({"Measure Holder": pd.array([pd.NA], dtype="Int64")})
    t["Price Threshold"] = pd.DataFrame({"Price Threshold": pd.array(range(0, 1001, 5), dtype="Int64")})
    t["Active Window Days"] = pd.DataFrame({"Active Window Days": pd.array(range(30, 731, 5), dtype="Int64")})
    pillars = ["P1 Scaling and access paths"] * 3 + ["P2 Indexing and sargability"] * 5 + ["P3 Query rewrites and correctness"] * 4 + ["P4 Window functions and event logic"] * 5
    t["Pattern"] = pd.DataFrame({"Pattern No": pd.array(range(1, 18), dtype="Int64"), "Pillar": np.array(pillars, dtype=object)})
    t.update(python_results())
    t["Pattern"]["Pattern"] = t["Pattern"]["Pattern No"].map(dict(zip(t["_ps_names"]["pattern_no"], t["_ps_names"]["pattern"]))).astype(object)
    del t["_ps_names"]

    # ---------------- Household Activity (code pattern 15 event table)
    cust = t["Customers"].set_index("CustomerId")["HouseholdId"]
    hh = o["CustomerId"].map(cust)
    ha = pd.DataFrame({"Household Id": hh, "Order Date": o["OrderDate"]}).dropna(subset=["Household Id"]).drop_duplicates()
    ha = ha.sort_values(["Household Id", "Order Date"], kind="stable").reset_index(drop=True)
    g = ha.groupby("Household Id", sort=False)["Order Date"]
    prev, nxt = g.shift(1), g.shift(-1)
    od = ha["Order Date"]
    ha["Previous Order Date"], ha["Next Order Date"] = prev, nxt
    ha["Is Entry"] = (prev.isna() | (prev + pd.Timedelta(days=365) < od)).astype("int64")
    exit_date = od + pd.Timedelta(days=366)
    ha["Exit Date"] = exit_date.where(nxt.isna() | (nxt - pd.Timedelta(days=365) > od))
    for c in ["Order Date", "Previous Order Date", "Next Order Date", "Exit Date"]:
        ha[c] = ha[c].to_numpy().astype("datetime64[D]")
    ha["Household Id"] = ha["Household Id"].astype("Int64")
    t["Household Activity"] = ha

    # ---------------- Product Price History (code pattern 16 event table)
    pp = ol.groupby(["ProductId", "ShipDate"], as_index=False, sort=True)["UnitPrice"].max()
    pp = pp.rename(columns={"ProductId": "Product Id", "ShipDate": "Ship Date", "UnitPrice": "Max Unit Price"})
    gp = pp.groupby("Product Id", sort=False)["Max Unit Price"]
    run = gp.cummax()
    pp["Previous Running Max Unit Price"] = run.groupby(pp["Product Id"]).shift(1)
    pp["Ship Day No"] = gp.cumcount() + 1
    pp["Is Record Price"] = ((pp["Ship Day No"] == 1) | (pp["Max Unit Price"] > pp["Previous Running Max Unit Price"]).fillna(False)).astype("int64")
    pp["Ship Date"] = pp["Ship Date"].to_numpy().astype("datetime64[D]")
    t["Product Price History"] = pp

    # ---------------- Products calculated column
    rec = pp.groupby("Product Id")["Is Record Price"].sum()
    t["Products"]["Record Price Days"] = t["Products"]["ProductId"].map(rec).astype("Int64")
    return t


PY_OUT = RAW.parent.parent / "_PythonNotebook" / "outputs"
ZWSP = chr(8203)


def _csv(name):
    d = pd.read_csv(PY_OUT / name, dtype=str, keep_default_na=False, encoding="utf-8")
    return d.replace("", None)


def _int(s):
    return pd.to_numeric(s).astype("Int64")


def _num(s):
    return pd.to_numeric(s).astype("float64")


def python_results():
    """The five Phase 4 tables, built with the same rules as their Power Query partitions."""
    out = {}
    b = _csv("benchmark_results.csv")
    role = b["variant_type"].map(lambda v: "Naive form" if v == "naive" else ("Recommended form" if v == "tuned" else "Alternative"))
    rid = _int(b["row_id"])
    test_sort = pd.Series(rid.values, index=b.index).groupby(b["test"]).transform("min")
    out["Benchmark Results"] = pd.DataFrame({
        "Row Id": rid, "Notebook": _int(b["notebook"]), "Pattern No": _int(b["pattern_no"]), "Test": b["test"].astype(object), "Variant": b["variant"].astype(object),
        "Variant Role": role.astype(object), "Variant Role Sort": _int(b["variant_type_sort"]), "Engine": b["engine"].astype(object), "Engine Sort": _int(b["engine_sort"]),
        "Rows in Table": _num(b["n_rows"]), "Timed Runs": _int(b["runs"]), "Median ms": _num(b["median_ms"]), "IQR ms": _num(b["iqr_ms"]), "Fastest ms": _num(b["min_ms"]),
        "Result Rows": _num(b["result_rows"]), "Result Match": b["result_match"].astype(object), "Plan Type": b["plan_type"].astype(object), "Note": b["note"].astype(object),
        "Test Sort": test_sort.astype("Int64")})
    p = _csv("pattern_summary.csv")
    out["Pattern Summary"] = pd.DataFrame({
        "Pattern No": _int(p["pattern_no"]), "Headline Comparison": p["headline_comparison"].astype(object), "Speed-up": _num(p["speedup"]),
        "Speed-up CI Low": _num(p["ci_low"]), "Speed-up CI High": _num(p["ci_high"]), "Gain Class": p["gain_class"].astype(object), "Gain Class Sort": _int(p["gain_sort"]),
        "Tests": _int(p["tests"]), "Variants Timed": _int(p["variants_timed"]), "Engines": p["engines"].astype(object), "Hypotheses": p["hypotheses"].astype(object),
        "Hypothesis Verdicts": p["hypothesis_verdicts"].astype(object), "Correctness Finding": p["correctness_finding"].astype(object),
        "Has Correctness Finding": _int(p["has_correctness_finding"]).map(lambda v: "Yes" if v == 1 else "No").astype(object), "Recommendation": p["recommendation"].astype(object)})
    out["_ps_names"] = p[["pattern", "pattern_no"]].assign(pattern_no=lambda d: _int(d["pattern_no"]))
    h = _csv("hypothesis_results.csv")
    out["Hypothesis Results"] = pd.DataFrame({
        "Hypothesis": h["id"].astype(object), "Pillar": h["pillar"].astype(object), "Statement": h["statement"].astype(object), "Decision Rule": h["decision_rule"].astype(object),
        "Measured": h["statistic"].astype(object), "Verdict": h["verdict"].astype(object), "Evidence": h["evidence"].astype(object), "Notebook": _int(h["notebook"]),
        "Hypothesis Sort": _int(h["sort"]), "Verdict Sort": _int(h["verdict_sort"])})
    a = _csv("analytics_results.csv")
    a["notebook_i"] = _int(a["notebook"])
    sets = a[["notebook_i", "result_set"]].drop_duplicates().sort_values(["notebook_i", "result_set"]).reset_index(drop=True)
    sets["Result Set Sort"] = range(1, len(sets) + 1)
    a = a.merge(sets, on=["notebook_i", "result_set"], how="left")
    rs = a["Result Set Sort"].astype(int)
    out["Analytics Results"] = pd.DataFrame({
        "Result Set": a["result_set"].astype(object), "Result Set Sort": rs.astype("Int64"),
        "Item": (a["item"] + rs.map(lambda k: ZWSP * k)).astype(object), "Item Sort": (rs * 100000 + _int(a["item_sort"])).astype("Int64"),
        "Series": (a["series"] + rs.map(lambda k: ZWSP * k)).astype(object), "Series Sort": (rs * 100000 + _int(a["series_sort"])).astype("Int64"),
        "Value": _num(a["value"]), "Unit": a["unit"].astype(object), "Notebook": a["notebook_i"]})
    sc = _csv("scaling_curves.csv")
    out["Scaling Curves"] = pd.DataFrame({
        "Access Path": sc["access_path"].astype(object), "Access Path Sort": _int(pd.to_numeric(sc["access_path_sort"]).round()), "Rows in Table": _int(sc["n_rows"]),
        "Median ms": _num(sc["median_ms"]), "Scaling Exponent": _num(sc["scaling_exponent"]), "Exponent CI Low": _num(sc["exponent_ci_low"]),
        "Exponent CI High": _num(sc["exponent_ci_high"])})
    return out


# relationships of the model: (many table, many column, one table, one column, active)
RELATIONSHIPS = [
    ("OrderLines", "OrderId", "Orders", "OrderId", True),
    ("OrderLines", "ProductId", "Products", "ProductId", True),
    ("Orders", "CampaignId", "Campaigns", "CampaignId", True),
    ("Orders", "CustomerId", "Customers", "CustomerId", True),
    ("Orders", "OrderDate", "Calendar", "Date", True),
    ("Orders", "ZipCode", "ZipCensus", "zcta5", True),
    ("OrderLines", "ShipDate", "Calendar", "Date", False),
    ("OrderLines", "BillDate", "Calendar", "Date", False),
    ("Subscribers", "StartDate", "Calendar", "Date", False),
    ("Subscribers", "StopDate", "Calendar", "Date", False),
    ("Household Activity", "Order Date", "Calendar", "Date", True),
    ("Household Activity", "Exit Date", "Calendar", "Date", False),
    ("Product Price History", "Product Id", "Products", "ProductId", True),
    ("Product Price History", "Ship Date", "Calendar", "Date", True),
    ("Benchmark Results", "Pattern No", "Pattern", "Pattern No", True),
    # Pattern Summary <-> Pattern is one-to-one with filtering in both directions: modelled as two paths
    ("Pattern Summary", "Pattern No", "Pattern", "Pattern No", True),
    ("Pattern", "Pattern No", "Pattern Summary", "Pattern No", True),
]

EXPECTED_ROWS = {"Calendar": 36890, "Campaigns": 239, "Customers": 189559, "OrderLines": 286017, "Orders": 192983, "Products": 4040,
                 "Subscribers": 5068035, "ZipCensus": 32989, "Household Activity": 187468, "Product Price History": 86422,
                 "Pattern": 17, "Price Threshold": 201, "Active Window Days": 141,
                 "Benchmark Results": 286, "Pattern Summary": 17, "Hypothesis Results": 13, "Analytics Results": 1429, "Scaling Curves": 30}

if __name__ == "__main__":
    import time
    t0 = time.time(); tabs = build()
    for k, v in tabs.items():
        print(f"{k:24s} {len(v):>9,d} rows  {'OK' if EXPECTED_ROWS.get(k, len(v)) == len(v) else 'MISMATCH'}")
    print("revenue", tabs["Orders"]["TotalPrice"].sum() / SCALE, tabs["OrderLines"]["TotalPrice"].sum() / SCALE, f"{time.time()-t0:.1f}s")
