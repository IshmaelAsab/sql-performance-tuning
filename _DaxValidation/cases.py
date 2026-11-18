"""Test grains (cases) for the DAX validation.

Each case is a filter context family: optional group-by columns plus optional filters.
The same specification drives (a) the DAX reference queries run against the Power BI model and
(b) the Python engine, so both sides evaluate exactly the same cells.

Run this file to (re)write reference/measures_catalog.* and reference/queries/*.dax:
    py -3.12 cases.py
"""
from __future__ import annotations
import csv, datetime as dt, json, os, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TMDL = ROOT / "PBIReport.SemanticModel" / "definition"
REF = HERE / "reference"
D = dt.date


def drange(a: dt.date, b: dt.date):
    return [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]


# group_by / filters use (table, column). Filter values are explicit lists.
CASES = [
    dict(id="G01_total", title="Grand total", group_by=[], filters={}),
    dict(id="G02_year", title="By calendar year", group_by=[("Calendar", "Year")], filters={}),
    dict(id="G03_year_month", title="By year-month (2005, 2006, 2015, 2016)", group_by=[("Calendar", "Year Month")],
         filters={("Calendar", "Year"): [2005, 2006, 2015, 2016]}),
    dict(id="G04_date", title="By day (four windows)", group_by=[("Calendar", "Date")],
         filters={("Calendar", "Date"): drange(D(2006, 1, 1), D(2006, 1, 7)) + drange(D(2009, 10, 4), D(2009, 10, 10))
                  + drange(D(2015, 12, 20), D(2016, 1, 5)) + drange(D(2016, 9, 14), D(2016, 9, 25))
                  + drange(D(2006, 12, 24), D(2007, 1, 3))}),
    dict(id="G05_state", title="By order state", group_by=[("Orders", "State")], filters={}),
    dict(id="G06_product_group", title="By product group", group_by=[("Products", "GroupName")], filters={}),
    dict(id="G07_market_channel_cohort", title="By market and channel, 26 Dec 2005 start cohort",
         group_by=[("Subscribers", "Market"), ("Subscribers", "Channel")], filters={("Calendar", "Date"): [D(2005, 12, 26)]}),
    dict(id="G08_market_rateplan", title="By market and rate plan", group_by=[("Subscribers", "Market"), ("Subscribers", "RatePlan")], filters={}),
    dict(id="G09_payment_year", title="By payment type and year (2009-2016)", group_by=[("Orders", "PaymentType"), ("Calendar", "Year")],
         filters={("Calendar", "Year"): list(range(2009, 2017))}),
    dict(id="G10_price_band", title="By order line price band", group_by=[("OrderLines", "Price Band")], filters={}),
    dict(id="G11_price_threshold", title="By price threshold parameter", group_by=[("Price Threshold", "Price Threshold")],
         filters={("Price Threshold", "Price Threshold"): [0, 5, 20, 100, 500, 1000]}),
    dict(id="G12_window_days_year", title="By active window parameter and year",
         group_by=[("Active Window Days", "Active Window Days"), ("Calendar", "Year")],
         filters={("Active Window Days", "Active Window Days"): [30, 180, 365, 730], ("Calendar", "Year"): [2010, 2014, 2016]}),
    dict(id="G13_census_state", title="By census state (includes the blank row for unmatched ZIP codes)", group_by=[("ZipCensus", "Stab")], filters={}),
    dict(id="G14_campaign_channel", title="By campaign channel", group_by=[("Campaigns", "Channel")], filters={}),
    dict(id="G15_days_since_holiday", title="By days since national holiday (2010-2015)", group_by=[("Calendar", "Days Since National Holiday")],
         filters={("Calendar", "Year"): list(range(2010, 2016))}),
    dict(id="G16_gender", title="By customer gender (includes empty and blank)", group_by=[("Customers", "Gender")], filters={}),
    dict(id="G17_record_price_days", title="By product record-price-day count", group_by=[("Products", "Record Price Days")], filters={}),
    dict(id="G18_product_sample", title="Sample of products", group_by=[("Products", "ProductId")],
         filters={("Products", "ProductId"): [10001, 10005, 10834, 11168, 11196, 12139, 12820, 13190, 10956, 12494, 13629, 11048, 12176, 10002, 14040]}),
    dict(id="G19_order_sample", title="Sample of orders", group_by=[("Orders", "OrderId")],
         filters={("Orders", "OrderId"): "SAMPLE"}),
    dict(id="G20_valid_dates", title="By subscriber date validity", group_by=[("Subscribers", "Has Valid Dates")], filters={}),
    dict(id="G21_weekday_2015", title="By weekday, 2015", group_by=[("Calendar", "DOW")], filters={("Calendar", "Year"): [2015]}),
    dict(id="G22_state_ma_fl_year", title="MA, FL, NY and unrecognised examples by year", group_by=[("Orders", "State"), ("Calendar", "Year")],
         filters={("Orders", "State"): ["MA", "FL", "NY", "PR", "ON", ""], ("Calendar", "Year"): [2011, 2013, 2016]}),
    dict(id="G23_recognised_state", title="By recognised-state flag", group_by=[("Orders", "Is Recognised State")], filters={}),
    dict(id="G24_holiday_type", title="By holiday type", group_by=[("Calendar", "HolidayType")], filters={}),
    dict(id="G26_pattern", title="By code pattern (Phase 4 results; bidirectional 1:1 to Pattern Summary)", group_by=[("Pattern", "Pattern No")], filters={}),
    dict(id="G27_hypothesis", title="By hypothesis", group_by=[("Hypothesis Results", "Hypothesis")], filters={}),
    dict(id="G28_access_path", title="By scaling access path", group_by=[("Scaling Curves", "Access Path")], filters={}),
    dict(id="G29_engine_role", title="By engine and variant role", group_by=[("Benchmark Results", "Engine"), ("Benchmark Results", "Variant Role")], filters={}),
    dict(id="G30_gain_class", title="By gain class (filter flows from Pattern Summary to Pattern and Benchmark Results)", group_by=[("Pattern Summary", "Gain Class")], filters={}),
    dict(id="G31_result_set", title="By analytics result set", group_by=[("Analytics Results", "Result Set")], filters={}),
    dict(id="G32_pillar_verdict", title="By pillar (Pattern) and correctness flag", group_by=[("Pattern", "Pillar"), ("Pattern Summary", "Has Correctness Finding")], filters={}),
    dict(id="G25_stop_type_year", title="By stop type and start/stop year (2004-2006)", group_by=[("Subscribers", "StopType"), ("Calendar", "Year")],
         filters={("Calendar", "Year"): [2004, 2005, 2006]}),
]


# ---------------------------------------------------------------- TMDL parsing
def parse_measures(path: Path = None):
    # DAXVAL_TMDL may point at another TMDL definition folder (e.g. a serialisation of the live model before it is saved)
    path = path or (Path(os.environ.get("DAXVAL_TMDL", TMDL)) / "tables" / "_Measures.tmdl")
    lines = path.read_text(encoding="utf-8").splitlines()
    out, i, desc = [], 0, []
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("\t/// "):
            desc.append(ln[5:]); i += 1; continue
        m = re.match(r"^\tmeasure (?:'((?:[^']|'')+)'|([^=]+?)) =(.*)$", ln)
        if not m:
            if ln.strip():
                desc = []
            i += 1; continue
        name = (m.group(1) or m.group(2)).replace("''", "'").strip()
        expr = [m.group(3).strip()] if m.group(3).strip() else []
        props = {}
        i += 1
        while i < len(lines) and (lines[i].startswith("\t\t") or not lines[i].strip()):
            l = lines[i]
            if l.startswith("\t\t\t"):
                expr.append(l[3:].rstrip())
            elif l.strip() and not expr[-1:] == ["```"]:
                pm = re.match(r"^\t\t(\w+): (.*)$", l)
                if pm:
                    props[pm.group(1)] = pm.group(2)
            if not l.strip() and i + 1 < len(lines) and not lines[i + 1].startswith("\t\t"):
                break
            i += 1
        expression = "\n".join(e for e in expr if e.strip() != "```").strip()
        out.append(dict(name=name, table="_Measures", displayFolder=props.get("displayFolder", ""),
                        formatString=props.get("formatString", ""), description=" ".join(desc), expression=expression))
        desc = []
    return out


# ---------------------------------------------------------------- DAX generation
def dax_value(v):
    if isinstance(v, dt.date):
        return f"DATE({v.year},{v.month},{v.day})"
    if isinstance(v, str):
        return '"' + v.replace('"', '""') + '"'
    return str(v)


def col_ref(tc):
    return f"'{tc[0]}'[{tc[1]}]"


def case_query(case, measure_names, sample_orders=None):
    filters = []
    for tc, vals in case["filters"].items():
        if vals == "SAMPLE":
            vals = sample_orders
        filters.append(f"TREATAS ( {{ {', '.join(dax_value(v) for v in vals)} }}, {col_ref(tc)} )")
    meas = ",\n    ".join(f'"@{n}", [{n}]' for n in measure_names)   # "@" avoids clashes with column names
    if case["group_by"]:
        parts = [col_ref(tc) for tc in case["group_by"]] + filters
        return "EVALUATE\nSUMMARIZECOLUMNS (\n    " + ",\n    ".join(parts) + ",\n    " + meas + "\n)\n"
    if filters:
        return "EVALUATE\nCALCULATETABLE (\n    ROW (\n    " + meas + "\n    ),\n    " + ",\n    ".join(filters) + "\n)\n"
    return "EVALUATE\nROW (\n    " + meas + "\n)\n"


SAMPLE_ORDERS = [1002854, 1002855, 1003046, 1010000, 1025000, 1050000, 1075000, 1100000, 1125000, 1150000, 1175000, 1190000, 1195000]


def main():
    measures = parse_measures()
    REF.mkdir(exist_ok=True)
    (REF / "queries").mkdir(exist_ok=True)
    (REF / "measures_catalog.json").write_text(json.dumps(measures, indent=1), encoding="utf-8")
    with open(REF / "measures_catalog.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(measures[0].keys())); w.writeheader(); w.writerows(measures)
    names = [m["name"] for m in measures]
    for c in CASES:
        (REF / "queries" / f"{c['id']}.dax").write_text(case_query(c, names, SAMPLE_ORDERS), encoding="utf-8")
    print(f"{len(measures)} measures in catalogue; {len(CASES)} case queries written")


if __name__ == "__main__":
    main()
