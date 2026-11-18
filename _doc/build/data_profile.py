r"""Profile each source dataset for the decision-science report: key facts computed from the notebook parquet
layers (built from _Data\raw, no database), and one small chart per dataset.

    py -3.12 -I data_profile.py      ->  data\profile.json, img\data\*.png
"""
from __future__ import annotations
import json
from pathlib import Path
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PQ = ROOT / "_PythonNotebook" / "_Data"
IMG = HERE / "img" / "data"
TEAL, GREY, RED, DARK = "#007C92", "#4A4D4E", "#E60000", "#25282B"


def q(sql):
    return duckdb.sql(sql.replace("@", str(PQ).replace("\\", "/") + "/")).fetchall()


def one(sql):
    return q(sql)[0]


def bar(name, labels, values, title, xlabel="", horizontal=False, colour=TEAL, fmt="{:,.0f}"):
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=160)
    if horizontal:
        ax.barh(labels[::-1], values[::-1], color=colour)
        for i, v in enumerate(values[::-1]):
            ax.text(v, i, " " + fmt.format(v), va="center", fontsize=8, color=DARK)
        ax.set_xlabel(xlabel, fontsize=8)
        ax.set_xlim(0, max(values) * 1.18)
    else:
        ax.bar([str(l) for l in labels], values, color=colour)
        for i, v in enumerate(values):
            ax.text(i, v, fmt.format(v), ha="center", va="bottom", fontsize=7, color=DARK)
        ax.set_ylabel(xlabel, fontsize=8)
        ax.set_ylim(0, max(values) * 1.15)
    from matplotlib.ticker import FuncFormatter
    (ax.xaxis if horizontal else ax.yaxis).set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}" if max(values) >= 100 else f"{v:,.1f}"))
    ax.set_title(title, fontsize=10, loc="left", color=DARK, fontweight="bold")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(IMG / f"{name}.png", facecolor="white")
    plt.close(fig)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    P = {}

    n, d0, d1, rev, cust, states, zips = one("select count(*), min(OrderDate), max(OrderDate), sum(TotalPrice), count(distinct CustomerId), count(distinct State), count(distinct ZipCode) from '@Orders.parquet'")
    pay = q("select PaymentType, count(*) c from '@Orders.parquet' group by 1 order by 2 desc")
    yr = q("select year(OrderDate) y, count(*) from '@Orders.parquet' group by 1 order by 1")
    P["Orders"] = dict(rows=n, first=str(d0)[:10], last=str(d1)[:10], revenue=float(rev), customers=cust, states=states, zips=zips,
                       payment=[(a, b) for a, b in pay], aov=float(rev) / n)
    bar("orders", [a for a, _ in yr], [b for _, b in yr], "Orders per year", "Orders")

    n, d0, d1, prods, free, rev, units = one("select count(*), min(ShipDate), max(ShipDate), count(distinct ProductId), sum(case when TotalPrice = 0 then 1 else 0 end), sum(TotalPrice), sum(NumUnits) from '@OrderLines.parquet'")
    bands = q("""select case when TotalPrice = 0 then '0 (free)' when TotalPrice < 10 then '0.01-9.99' when TotalPrice < 25 then '10-24.99'
                 when TotalPrice < 50 then '25-49.99' when TotalPrice < 100 then '50-99.99' when TotalPrice < 200 then '100-199.99' else '200+' end b,
                 min(TotalPrice) m, count(*) from '@OrderLines.parquet' group by 1 order by 2""")
    P["OrderLines"] = dict(rows=n, first=str(d0)[:10], last=str(d1)[:10], products=prods, free=free, revenue=float(rev), units=int(units))
    bar("orderlines", [a for a, _, _ in bands], [c for _, _, c in bands], "Order lines by line total (USD)", "Order lines")

    n, hh, g = one("select count(*), count(distinct HouseholdId), count(distinct Gender) from '@Customers.parquet'")
    gen = q("select coalesce(nullif(Gender, ''), '(empty)') g, count(*) from '@Customers.parquet' group by 1 order by 2 desc")
    multi = one("select count(*) from (select HouseholdId from '@Customers.parquet' group by 1 having count(*) > 1)")[0]
    P["Customers"] = dict(rows=n, households=hh, multi_households=multi, gender=[(a, b) for a, b in gen])
    bar("customers", [a for a, _ in gen], [b for _, b in gen], "Customers by recorded gender", "Customers", colour=GREY)

    n, groups, instock, p50 = one("select count(*), count(distinct GroupName), sum(case when IsInStock = 'Y' then 1 else 0 end), median(FullPrice) from '@Products.parquet'")
    grp = q("select GroupName, count(*) from '@Products.parquet' group by 1 order by 2 desc")
    P["Products"] = dict(rows=n, groups=groups, in_stock=instock, median_price=float(p50), by_group=[(a, b) for a, b in grp])
    bar("products", [a for a, _ in grp], [b for _, b in grp], "Products by product group", "", horizontal=True)

    n, ch = one("select count(*), count(distinct Channel) from '@Campaigns.parquet'")
    chan = q("select Channel, count(*) from '@Campaigns.parquet' group by 1 order by 2 desc")
    P["Campaigns"] = dict(rows=n, channels=ch, by_channel=[(a, b) for a, b in chan])
    bar("campaigns", [a for a, _ in chan], [b for _, b in chan], "Campaigns by channel", "", horizontal=True, colour=GREY)

    n, d0, d1, stopped, markets, plans, nostart = one("""select count(*), min(StartDate), max(StartDate), sum(case when StopDate is not null then 1 else 0 end),
        count(distinct Market), count(distinct RatePlan), sum(case when StartDate is null then 1 else 0 end) from '@Subscribers.parquet'""")
    mk = q("select Market, count(*), avg(case when StopDate is not null then 1.0 else 0 end) from '@Subscribers.parquet' group by 1 order by 2 desc")
    sy = q("select year(StartDate) y, count(*) from '@Subscribers.parquet' where StartDate >= '1998-01-01' group by 1 order by 1")
    P["Subscribers"] = dict(rows=n, first=str(d0)[:10], last=str(d1)[:10], stopped=stopped, markets=markets, rate_plans=plans, no_start=nostart,
                            by_market=[(a, b, float(c)) for a, b, c in mk])
    bar("subscribers", [a for a, _ in sy], [b for _, b in sy], "Subscriber starts per year (1998 onwards)", "Starts", colour=TEAL)

    n, d0, d1, hol = one("select count(*), min(Date), max(Date), sum(case when HolidayType is not null and HolidayType <> '' then 1 else 0 end) from '@Calendar.parquet'")
    ht = q("select HolidayType, count(*) from '@Calendar.parquet' where HolidayType is not null and HolidayType <> '' group by 1 order by 2 desc")
    P["Calendar"] = dict(rows=n, first=str(d0)[:10], last=str(d1)[:10], holiday_days=hol, by_type=[(a, b) for a, b in ht])
    bar("calendar", [a for a, _ in ht], [b for _, b in ht], "Holiday days by holiday type (1950-2050)", "", horizontal=True, colour=GREY)

    n, st, pop, hhs = one("select count(*), count(distinct Stab), sum(TotPop), sum(TotHHs) from '@ZipCensus.parquet'")
    tp = q("select Stab, sum(TotPop) p from '@ZipCensus.parquet' group by 1 order by 2 desc limit 10")
    inc = one("select median(MedianHHInc) from '@ZipCensus.parquet' where TotPop > 0")[0]
    P["ZipCensus"] = dict(rows=n, states=st, population=int(pop), households=int(hhs), median_zip_income=float(inc))
    bar("zipcensus", [a for a, _ in tp], [b / 1e6 for _, b in tp], "Population of the ten largest states (millions)", "", horizontal=True, fmt="{:.1f}M")

    (HERE / "data" / "profile.json").write_text(json.dumps(P, indent=1, default=str), encoding="utf-8")
    for k, v in P.items():
        print(k, {a: b for a, b in v.items() if not isinstance(b, list)})


if __name__ == "__main__":
    main()
