"""Python re-implementation of every DAX measure in the semantic model.

The engine reproduces the parts of DAX evaluation the measures rely on:
  * filter context as per-column value filters plus row filters, with CALCULATE override / KEEPFILTERS semantics;
  * filter propagation from the one side to the many side of active relationships, USERELATIONSHIP,
    and the blank row that the one side receives for unmatched or blank keys;
  * BLANK rules: aggregations over no rows return BLANK, BLANK arithmetic, DIVIDE, BLANK in comparisons;
  * Fixed Decimal arithmetic (4 decimals) for money columns;
  * FORMAT for the headline texts.

One function per measure, registered under the measure's model name. Values are returned as
int, float, decimal.Decimal (fixed decimal), datetime.date, str or None (BLANK).
"""
from __future__ import annotations
import datetime as dt
import math
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
import pandas as pd
from pipeline import RELATIONSHIPS, SCALE

D64 = "datetime64[D]"
MEASURES: dict[str, callable] = {}


def measure(name):
    def deco(fn):
        MEASURES[name] = fn
        return fn
    return deco


# ------------------------------------------------------------------ filter context
class Ctx:
    """Immutable filter context. cols: (table, column) -> boolean array over the column's value domain
    (last slot = BLANK). masks: (table, boolean row array) row filters that always intersect."""
    __slots__ = ("cols", "masks", "cache")

    def __init__(self, cols=None, masks=()):
        self.cols = cols or {}
        self.masks = masks
        self.cache = {}

    def set(self, t, c, allowed):          # CALCULATE filter argument: replaces the filter on that column
        cols = dict(self.cols); cols[(t, c)] = allowed
        return Ctx(cols, self.masks)

    def keep(self, t, c, allowed):         # KEEPFILTERS: intersects with the existing filter
        cols = dict(self.cols)
        cols[(t, c)] = allowed & cols[(t, c)] if (t, c) in cols else allowed
        return Ctx(cols, self.masks)

    def keep_rows(self, t, mask):          # KEEPFILTERS ( FILTER ( ALL ( col1, col2 ), ... ) )
        return Ctx(self.cols, self.masks + ((t, mask),))

    def remove_table(self, t):             # REMOVEFILTERS ( 'Table' )
        return Ctx({k: v for k, v in self.cols.items() if k[0] != t}, tuple(m for m in self.masks if m[0] != t))

    def remove_col(self, t, c):
        return Ctx({k: v for k, v in self.cols.items() if k != (t, c)}, self.masks)


def REL(many, col):
    for i, r in enumerate(RELATIONSHIPS):
        if r[0] == many and r[1] == col:
            return i
    raise KeyError((many, col))


# ------------------------------------------------------------------ engine
class Engine:
    def __init__(self, tables: dict[str, pd.DataFrame]):
        self.t = tables
        self._enc, self._val, self._fk = {}, {}, {}
        self.const = {}
        self.empty = Ctx()

    # ---- column access
    def enc(self, t, c):
        """(codes, uniques): codes index into uniques; code == len(uniques) means BLANK."""
        k = (t, c)
        if k not in self._enc:
            s = self.t[t][c]
            codes, uniq = pd.factorize(s, use_na_sentinel=True)
            codes = codes.astype(np.int64)
            if isinstance(uniq, pd.api.extensions.ExtensionArray):
                uniq = uniq.to_numpy(dtype="int64" if str(s.dtype) == "Int64" else None)
            uniq = np.asarray(uniq)
            if uniq.dtype.kind == "M":
                uniq = uniq.astype(D64)
            codes[codes < 0] = len(uniq)
            self._enc[k] = (codes, uniq)
        return self._enc[k]

    def val(self, t, c):
        """(values, is_blank) as plain numpy arrays (blank positions hold 0 / NaT)."""
        k = (t, c)
        if k not in self._val:
            s = self.t[t][c]
            na = pd.isna(s).to_numpy()
            if str(s.dtype) == "Int64":
                v = s.fillna(0).to_numpy(dtype="int64")
            else:
                v = s.to_numpy()
                if v.dtype.kind == "M":
                    v = v.astype(D64)
            self._val[k] = (v, na)
        return self._val[k]

    def fk(self, ri):
        """Row position in the one-side table for every many-side row; -1 = no match (blank row)."""
        if ri not in self._fk:
            mt, mc, ot, oc, _ = RELATIONSHIPS[ri]
            mv, mna = self.val(mt, mc)
            ov, _ = self.val(ot, oc)
            pos = pd.Index(ov).get_indexer(mv)
            pos[mna] = -1
            self._fk[ri] = pos
        return self._fk[ri]

    # ---- allowed-value arrays
    def allow(self, t, c, fn, blank=False):
        """Boolean domain array from a predicate over the unique values; blank = predicate value for BLANK."""
        _, uniq = self.enc(t, c)
        out = np.zeros(len(uniq) + 1, dtype=bool)
        if len(uniq):
            out[:-1] = fn(uniq)
        out[-1] = blank
        return out

    def allow_values(self, t, c, values):
        _, uniq = self.enc(t, c)
        vals = [v for v in values if v is not None]
        out = np.zeros(len(uniq) + 1, dtype=bool)
        if vals:
            if uniq.dtype.kind == "M":
                vals = np.array(vals, dtype=D64)
            elif uniq.dtype == object:        # DAX text comparison ignores case
                low = {str(v).casefold() for v in vals}
                out[:-1] = np.array([str(u).casefold() in low for u in uniq], dtype=bool)
                vals = None
            if vals is not None:
                out[:-1] = np.isin(uniq, vals)
        out[-1] = any(v is None for v in values)
        return out

    # ---- visibility
    def _used_rels(self, t, userel, exclude):
        direct_targets = {RELATIONSHIPS[ri][2] for ri in userel if RELATIONSHIPS[ri][0] == t}
        for ri, (mt, mc, ot, oc, active) in enumerate(RELATIONSHIPS):
            if mt != t or ot in exclude:
                continue
            if ri in userel:
                yield ri, ot
            elif active and ot not in direct_targets:   # USERELATIONSHIP replaces the active path to the same table
                yield ri, ot

    def blank_visible(self, t, ctx, userel=frozenset(), exclude=frozenset()):
        for (tt, c), allowed in ctx.cols.items():
            if tt == t and not allowed[-1]:
                return False
        if any(tt == t for tt, _ in ctx.masks):
            return False
        direct = {RELATIONSHIPS[ri][2] for ri in userel if RELATIONSHIPS[ri][0] == t}
        for ri, ot in self._used_rels(t, userel, exclude):
            if not self.blank_visible(ot, ctx, userel, exclude | direct | {t}):
                return False
        return True

    def rows(self, t, ctx, userel=frozenset(), exclude=frozenset()):
        """Boolean mask of the rows of table t visible in the filter context."""
        userel = frozenset(userel)
        key = ("rows", t, userel, exclude)
        if key in ctx.cache:
            return ctx.cache[key]
        n = len(self.t[t])
        mask = np.ones(n, dtype=bool)
        for (tt, c), allowed in ctx.cols.items():
            if tt == t:
                mask &= allowed[self.enc(t, c)[0]]
        for tt, m in ctx.masks:
            if tt == t:
                mask &= m
        # a USERELATIONSHIP path straight to table X takes precedence over indirect active paths to X
        direct = {RELATIONSHIPS[ri][2] for ri in userel if RELATIONSHIPS[ri][0] == t}
        for ri, ot in self._used_rels(t, userel, exclude):
            ex = exclude | (direct - {ot}) | {t}
            if not self._filters_reach(ot, ctx, userel, ex):
                continue
            om = self.rows(ot, ctx, userel, ex)
            ext = np.append(om, self.blank_visible(ot, ctx, userel, ex))
            mask &= ext[self.fk(ri)]
        ctx.cache[key] = mask
        return mask

    def _filters_reach(self, t, ctx, userel, exclude):
        if any(tt == t for tt, _ in ctx.cols) or any(tt == t for tt, _ in ctx.masks):
            return True
        return any(self._filters_reach(ot, ctx, userel, exclude | {t}) for _, ot in self._used_rels(t, userel, exclude))

    # ---- aggregations (None = BLANK)
    def count(self, t, ctx, userel=frozenset()):
        n = int(self.rows(t, ctx, userel).sum())
        return n or None

    def sum_int(self, t, c, ctx, userel=frozenset()):
        v, na = self.val(t, c)
        m = self.rows(t, ctx, userel) & ~na
        return int(v[m].sum()) if m.any() else None

    def sum_money(self, t, c, ctx):
        s = self.sum_int(t, c, ctx)
        return None if s is None else Decimal(s) / SCALE

    def minmax_money(self, t, c, ctx, fn):
        v, na = self.val(t, c)
        m = self.rows(t, ctx) & ~na
        return Decimal(int(fn(v[m]))) / SCALE if m.any() else None

    def avg_money(self, t, c, ctx):
        v, na = self.val(t, c)
        m = self.rows(t, ctx) & ~na
        return money_div(Decimal(int(v[m].sum())) / SCALE, int(m.sum())) if m.any() else None

    def distinct_count(self, t, c, ctx, noblank=False, userel=frozenset()):
        codes, uniq = self.enc(t, c)
        seen = np.zeros(len(uniq) + 1, dtype=bool)
        seen[codes[self.rows(t, ctx, userel)]] = True
        # DISTINCTCOUNT counts BLANK values stored in the column, but not the blank row a relationship adds
        # (verified against the model: reference\probes\P01_distinctcount_blank_row.dax)
        n = int(seen[:-1].sum()) + (0 if noblank else int(seen[-1]))
        return n or None

    def _has_blank_row(self, t):
        """A one-side table has a blank row when any relationship into it has unmatched or blank keys."""
        k = ("blankrow", t)
        if k not in self.const:
            self.const[k] = any((self.fk(ri) < 0).any() for ri, r in enumerate(RELATIONSHIPS) if r[2] == t)
        return self.const[k]

    def visible_values(self, t, c, ctx):
        """VALUES ( t[c] ) as a boolean domain array (BLANK slot includes the blank row when visible)."""
        codes, uniq = self.enc(t, c)
        seen = np.zeros(len(uniq) + 1, dtype=bool)
        seen[codes[self.rows(t, ctx)]] = True
        if self.blank_visible(t, ctx) and self._has_blank_row(t):
            seen[-1] = True
        return seen

    # ---- measure evaluation with per-context memo
    def m(self, name, ctx):
        key = ("m", name)
        if key not in ctx.cache:
            ctx.cache[key] = MEASURES[name](self, ctx)
        return ctx.cache[key]

    def constant(self, name, fn):
        if name not in self.const:
            self.const[name] = fn()
        return self.const[name]


# ------------------------------------------------------------------ scalar helpers
def money_div(a, b):
    """Fixed Decimal divided by a whole number stays Fixed Decimal, rounded to 4 decimals."""
    if a is None or not b:
        return None
    return (Decimal(a) / Decimal(b)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def divide(a, b):
    if a is None or not b:
        return None
    return float(a) / float(b)


def sub(a, b):
    if a is None and b is None:
        return None
    return (a or 0) - (b or 0)


def to_date(x):
    return None if x is None or (isinstance(x, np.datetime64) and np.isnat(x)) else pd.Timestamp(x).date()


def fmt_num(x, pattern):
    """FORMAT for the numeric patterns used by the headline measures. BLANK formats as an empty string."""
    if x is None:
        return ""
    d = Decimal(repr(float(x))) if not isinstance(x, (int, Decimal)) else Decimal(x)
    pct = pattern.endswith("%")
    if pct:
        d *= 100; pattern = pattern[:-1]
    prefix = "$" if pattern.startswith("$") else ""
    pattern = pattern.lstrip("$")
    decimals = len(pattern.split(".")[1]) if "." in pattern else 0
    q = d.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    body = f"{q:,.{decimals}f}" if "," in pattern else f"{q:.{decimals}f}"
    return prefix + body + ("%" if pct else "")


def fmt_date(d):
    return "" if d is None else f"{d.day} {d.strftime('%b')} {d.year}"


def np_date(d):
    return np.datetime64(d, "D")


# ------------------------------------------------------------------ constants (REMOVEFILTERS ())
def last_order_date(E):
    return E.constant("lod", lambda: E.val("Orders", "OrderDate")[0].max())


def first_order_date(E):
    return E.constant("fod", lambda: E.val("Orders", "OrderDate")[0].min())


def last_subscriber_date(E):
    def f():
        v, na = E.val("Subscribers", "StartDate")
        return v[~na].max()
    return E.constant("lsd", f)


def top_product_id(E):
    def f():
        v, _ = E.val("OrderLines", "ProductId")
        ids, cnt = np.unique(v, return_counts=True)
        return int(ids[cnt == cnt.max()].min())
    return E.constant("top", f)


# ------------------------------------------------------------------ 00 Base
@measure("Orders")
def _(E, c): return E.count("Orders", c)

@measure("Order Revenue")
def _(E, c): return E.sum_money("Orders", "TotalPrice", c)

@measure("Average Order Value")
def _(E, c): return money_div(E.m("Order Revenue", c), E.m("Orders", c))

@measure("Order Lines")
def _(E, c): return E.count("OrderLines", c)

@measure("Line Revenue")
def _(E, c): return E.sum_money("OrderLines", "TotalPrice", c)

@measure("Units")
def _(E, c): return E.sum_int("OrderLines", "NumUnits", c)

@measure("Customers")
def _(E, c): return E.count("Customers", c)

@measure("Households")
def _(E, c): return E.distinct_count("Customers", "HouseholdId", c)

@measure("Products")
def _(E, c): return E.count("Products", c)

@measure("Subscribers")
def _(E, c): return E.count("Subscribers", c)

@measure("ZIP Codes")
def _(E, c): return E.count("ZipCensus", c)

@measure("Population")
def _(E, c): return E.sum_int("ZipCensus", "TotPop", c)

@measure("Last Order Date")
def _(E, c): return to_date(last_order_date(E))

@measure("First Order Date")
def _(E, c): return to_date(first_order_date(E))

@measure("Last Subscriber Date")
def _(E, c): return to_date(last_subscriber_date(E))


# ------------------------------------------------------------------ 02 Scaling and Hygiene
@measure("Max Line Price")
def _(E, c): return E.minmax_money("OrderLines", "TotalPrice", c, np.max)

@measure("Min Non-Free Line Price")
def _(E, c): return E.minmax_money("OrderLines", "TotalPrice", c.keep("OrderLines", "TotalPrice", E.allow("OrderLines", "TotalPrice", lambda u: u > 0)), np.min)

@measure("Free Lines")
def _(E, c): return E.m("Order Lines", c.keep("OrderLines", "TotalPrice", E.allow("OrderLines", "TotalPrice", lambda u: u == 0, blank=True)))

@measure("Free Line %")
def _(E, c): return divide(E.m("Free Lines", c), E.m("Order Lines", c))

@measure("Distinct Payment Types")
def _(E, c): return E.distinct_count("Orders", "PaymentType", c)

@measure("Recent Orders (100 Days)")
def _(E, c):
    ref = np_date(E.m("Order Reference Date", c)) - np.timedelta64(100, "D")
    return E.m("Orders", c.keep("Orders", "OrderDate", E.allow("Orders", "OrderDate", lambda u: u > ref)))

@measure("Orders with Customer Match")
def _(E, c): return E.m("Orders", c.keep("Customers", "CustomerId", E.allow("Customers", "CustomerId", lambda u: np.ones(len(u), bool))))

@measure("Orders without Customer")
def _(E, c): return sub(E.m("Orders", c), E.m("Orders with Customer Match", c))

@measure("ZIP Codes in A States")
def _(E, c):
    a = E.allow("ZipCensus", "Stab", lambda u: np.array([str(x)[:1].casefold() == "a" for x in u], bool))
    return E.m("ZIP Codes", c.keep("ZipCensus", "Stab", a))


# ------------------------------------------------------------------ 03 Index and Selectivity
def _price(E, c, fn, blank=False):
    return c.keep("OrderLines", "TotalPrice", E.allow("OrderLines", "TotalPrice", fn, blank=blank))

@measure("Lines at Price Threshold")
def _(E, c):
    p = E.m("Selected Price Threshold", c) * SCALE
    return E.m("Order Lines", _price(E, c, lambda u: u == p, blank=(p == 0)))

@measure("Price Selectivity %")
def _(E, c): return divide(E.m("Lines at Price Threshold", c), E.m("Order Lines", c))

@measure("Lines above Price Threshold")
def _(E, c):
    p = E.m("Selected Price Threshold", c) * SCALE
    return E.m("Order Lines", _price(E, c, lambda u: u > p))

@measure("Lines Price 100 to 200")
def _(E, c): return E.m("Order Lines", _price(E, c, lambda u: (u >= 100 * SCALE) & (u <= 200 * SCALE)))

@measure("Lines Price in List")
def _(E, c): return E.m("Order Lines", _price(E, c, lambda u: np.isin(u, [0, 20 * SCALE, 100 * SCALE])))

@measure("Free Lines with 2+ Units")
def _(E, c):
    c2 = _price(E, c, lambda u: u == 0, blank=True).keep("OrderLines", "NumUnits", E.allow("OrderLines", "NumUnits", lambda u: u >= 2))
    return E.m("Order Lines", c2)

@measure("Top-2 Price Lines with Ties")
def _(E, c):
    v, _na = E.val("OrderLines", "TotalPrice")
    x = v[E.rows("OrderLines", c)]
    if len(x) == 0:
        return None
    if len(x) <= 2:
        return int(len(x))
    second = np.partition(x, -2)[-2]
    return int((x >= second).sum())

@measure("Distinct Line Prices")
def _(E, c): return E.distinct_count("OrderLines", "TotalPrice", c)

@measure("Subscriber Starts")
def _(E, c):
    c2 = c.keep("Subscribers", "StartDate", E.allow("Subscribers", "StartDate", lambda u: np.ones(len(u), bool)))
    return E.count("Subscribers", c2, userel={REL("Subscribers", "StartDate")})

@measure("Cohort Stops")
def _(E, c): return E.m("Subscriber Starts", c.keep("Subscribers", "StopType", E.allow("Subscribers", "StopType", lambda u: np.array([x != "" for x in u], bool))))

@measure("Stop Rate")
def _(E, c): return divide(E.m("Cohort Stops", c), E.m("Subscriber Starts", c))

@measure("Stop Rate Std Error")
def _(E, c):
    p, n = E.m("Stop Rate", c), E.m("Subscriber Starts", c)
    if not n or n <= 0 or p is None:      # BLANK * ( 1 - BLANK ) is BLANK, and SQRT ( BLANK ) is BLANK
        return None
    return math.sqrt(p * (1 - p) / n)

@measure("Stop Rate CI Lower")
def _(E, c):
    se = E.m("Stop Rate Std Error", c)
    return None if se is None else (E.m("Stop Rate", c) or 0.0) - 1.96 * se

@measure("Stop Rate CI Upper")
def _(E, c):
    se = E.m("Stop Rate Std Error", c)
    return None if se is None else (E.m("Stop Rate", c) or 0.0) + 1.96 * se

def _avg_group_price(E, c, group):
    c2 = c.keep("Products", "GroupName", E.allow_values("Products", "GroupName", [group]))
    c2 = c2.keep("Products", "FullPrice", E.allow("Products", "FullPrice", lambda u: u < 100 * SCALE, blank=True))
    return E.avg_money("OrderLines", "UnitPrice", c2)

@measure("Avg Calendar Unit Price under 100")
def _(E, c): return _avg_group_price(E, c, "CALENDAR")

@measure("Avg Book Unit Price under 100")
def _(E, c): return _avg_group_price(E, c, "BOOK")


# ------------------------------------------------------------------ 04 Rewrites and Data Quality
@measure("Orders MA or NY")
def _(E, c): return E.m("Orders", c.keep("Orders", "State", E.allow_values("Orders", "State", ["MA", "NY"])))

@measure("Paid Lines Boston or Miami")
def _(E, c):
    def f():
        st = np.array([str(x).casefold() if x is not None else None for x in E.t["Orders"]["State"]], dtype=object)
        ci = np.array([str(x).casefold() if x is not None else None for x in E.t["Orders"]["City"]], dtype=object)
        return ((st == "ma") & (ci == "boston")) | ((st == "fl") & (ci == "miami"))
    m = E.constant("bosmia", f)
    return E.m("Order Lines", _price(E, c.keep_rows("Orders", m), lambda u: u > 0))

@measure("Holiday Ship-or-Bill Lines")
def _(E, c):
    c2 = c.set("Calendar", "HolidayType", E.allow_values("Calendar", "HolidayType", ["national"]))
    ship = E.rows("OrderLines", c2, userel={REL("OrderLines", "ShipDate")})
    bill = E.rows("OrderLines", c2, userel={REL("OrderLines", "BillDate")})
    return int((ship | bill).sum()) or None

@measure("High-Income ZIP Orders")
def _(E, c):
    def f():
        hh, hna = E.val("ZipCensus", "MedianHHInc"); fa, fna = E.val("ZipCensus", "MedianFamInc")
        return ((hh > 250000 * SCALE) & ~hna) | ((fa > 250000 * SCALE) & ~fna)
    return E.m("Orders", c.keep_rows("ZipCensus", E.constant("highinc", f)))

def _unrec(E, c):
    return c.keep("Orders", "Is Recognised State", E.allow_values("Orders", "Is Recognised State", ["No"]))

@measure("Unrecognised State Orders")
def _(E, c): return E.m("Orders", _unrec(E, c))

@measure("Unrecognised States")
def _(E, c): return E.distinct_count("Orders", "State", _unrec(E, c))

@measure("Order States")
def _(E, c): return E.distinct_count("Orders", "State", c)

def _state_to_stab(E):
    """For each Orders[State] domain slot, the matching ZipCensus[Stab] domain slot (or -1). Text match ignores case."""
    def f():
        _, su = E.enc("Orders", "State"); _, zu = E.enc("ZipCensus", "Stab")
        zi = {str(z).casefold(): i for i, z in enumerate(zu)}
        return np.array([zi.get(str(s).casefold(), -1) for s in su] + [-1])
    return E.constant("state2stab", f)

@measure("ZIP Codes in Order States")
def _(E, c):
    states = E.visible_values("Orders", "State", c)
    _, zu = E.enc("ZipCensus", "Stab")
    allowed = np.zeros(len(zu) + 1, bool)
    idx = _state_to_stab(E)[states]
    allowed[idx[idx >= 0]] = True
    allowed[-1] = bool(states[-1])
    return E.count("ZipCensus", c.set("ZipCensus", "Stab", allowed))      # TREATAS replaces the filter on Stab

@measure("Join Inflation Rows")
def _(E, c):
    codes, su = E.enc("Orders", "State")
    orders_by_state = np.bincount(codes[E.rows("Orders", c)], minlength=len(su) + 1)
    zcodes, zu = E.enc("ZipCensus", "Stab")
    zips_by_stab = np.bincount(zcodes[E.rows("ZipCensus", c.remove_col("ZipCensus", "Stab"))], minlength=len(zu) + 1)
    map_ = _state_to_stab(E)
    total, any_ = 0, False
    for s in np.nonzero(orders_by_state)[0]:
        z = zips_by_stab[map_[s]] if map_[s] >= 0 else 0
        total += int(orders_by_state[s]) * (int(z) if z else 1)
        any_ = True
    return total if any_ else None

@measure("Join Inflation Factor")
def _(E, c): return divide(E.m("Join Inflation Rows", c), E.m("Orders", c))

@measure("Orders ZIP Not in Census")
def _(E, c): return E.m("Orders", c.keep("ZipCensus", "zcta5", E.allow("ZipCensus", "zcta5", lambda u: np.zeros(len(u), bool), blank=True)))

@measure("Top Product Orders")
def _(E, c):
    p = top_product_id(E)
    return E.distinct_count("OrderLines", "OrderId", c.keep("OrderLines", "ProductId", E.allow_values("OrderLines", "ProductId", [p])))

@measure("States without Top Product")
def _(E, c):
    p = top_product_id(E)
    codes, su = E.enc("Orders", "State")
    vis = np.zeros(len(su) + 1, bool); vis[codes[E.rows("Orders", c)]] = True
    lines = E.rows("OrderLines", c.set("OrderLines", "ProductId", E.allow_values("OrderLines", "ProductId", [p])))
    has = np.zeros(len(su) + 1, bool); has[codes[E.fk(REL("OrderLines", "OrderId"))[lines]]] = True
    return int((vis & ~has).sum()) or None


# ------------------------------------------------------------------ 05 Windows and Events
@measure("ZIP Share of State Population")
def _(E, c):
    stabs = E.visible_values("ZipCensus", "Stab", c)
    state_pop = E.m("Population", c.remove_table("ZipCensus").set("ZipCensus", "Stab", stabs))
    return divide(E.m("Population", c), state_pop)

@measure("Top ZIP Share of State")
def _(E, c):
    def f():
        pop, na = E.val("ZipCensus", "TotPop"); codes, zu = E.enc("ZipCensus", "Stab")
        tot = np.bincount(codes[~na], weights=pop[~na].astype("float64"), minlength=len(zu) + 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            share = np.where(tot[codes] > 0, pop / tot[codes], np.nan)
        share[na] = np.nan
        return share
    share = E.constant("zipshare", f)[E.rows("ZipCensus", c)]
    share = share[~np.isnan(share)]
    return float(share.max()) if len(share) else None

@measure("Subscriber Stops")
def _(E, c):
    c2 = c.keep("Subscribers", "StopDate", E.allow("Subscribers", "StopDate", lambda u: np.ones(len(u), bool)))
    return E.count("Subscribers", c2, userel={REL("Subscribers", "StopDate")})

@measure("Net Subscriber Change")
def _(E, c): return sub(E.m("Subscriber Starts", c), E.m("Subscriber Stops", c))

def _calendar_bounds(E, c):
    v, _ = E.val("Calendar", "Date")
    x = v[E.rows("Calendar", c)]
    return (x.min(), x.max()) if len(x) else (None, None)

def _upto(E, c, d):
    """REMOVEFILTERS ( 'Calendar' ), 'Calendar'[Date] <= d   (BLANK <= d is TRUE in DAX)."""
    return c.remove_table("Calendar").set("Calendar", "Date", E.allow("Calendar", "Date", lambda u: u <= d, blank=True))

@measure("Active Subscribers")
def _(E, c):
    last = last_subscriber_date(E)
    lo, hi = _calendar_bounds(E, c)
    if lo is None or not lo <= last:
        return None
    c2 = _upto(E, c, min(hi, last)).keep("Subscribers", "Has Valid Dates", E.allow_values("Subscribers", "Has Valid Dates", ["Yes"]))
    return sub(E.m("Subscriber Starts", c2), E.m("Subscriber Stops", c2))

@measure("Active Subscribers (Scan Method)")
def _(E, c):
    last = last_subscriber_date(E)
    lo, hi = _calendar_bounds(E, c)
    if lo is None or not lo <= last:
        return None
    d = min(hi, last)
    c2 = c.remove_table("Calendar")
    c2 = c2.set("Subscribers", "StartDate", E.allow("Subscribers", "StartDate", lambda u: u <= d, blank=False))
    c2 = c2.set("Subscribers", "StopDate", E.allow("Subscribers", "StopDate", lambda u: u > d, blank=True))
    return E.count("Subscribers", c2)

def _households_of_orders(E, c):
    """DISTINCTCOUNTNOBLANK ( Customers[HouseholdId] ) restricted to customers of the visible orders."""
    pos = E.fk(REL("Orders", "CustomerId"))[E.rows("Orders", c)]
    pos = pos[pos >= 0]
    hh, na = E.val("Customers", "HouseholdId")
    cm = np.zeros(len(hh), bool); cm[pos] = True
    cm &= E.rows("Customers", c) & ~na
    return int(len(np.unique(hh[cm]))) or None

@measure("Ordering Households")
def _(E, c): return _households_of_orders(E, c)

@measure("Active Households")
def _(E, c):
    last = last_order_date(E)
    lo, hi = _calendar_bounds(E, c)
    if lo is None or not lo <= last:
        return None
    d = min(hi, last)
    n = np.timedelta64(int(E.m("Selected Window Days", c)), "D")
    c2 = c.remove_table("Calendar").set("Calendar", "Date", E.allow("Calendar", "Date", lambda u: (u >= d - n) & (u <= d), blank=False))
    return _households_of_orders(E, c2)

@measure("Household Entries")
def _(E, c): return E.sum_int("Household Activity", "Is Entry", c)

@measure("Household Exits")
def _(E, c):
    c2 = c.keep("Household Activity", "Exit Date", E.allow("Household Activity", "Exit Date", lambda u: np.ones(len(u), bool)))
    return E.count("Household Activity", c2, userel={REL("Household Activity", "Exit Date")})

@measure("Active Households 365 (Event Method)")
def _(E, c):
    last = last_order_date(E)
    lo, hi = _calendar_bounds(E, c)
    if lo is None or not lo <= last:
        return None
    c2 = _upto(E, c, min(hi, last))
    return sub(E.m("Household Entries", c2), E.m("Household Exits", c2))

@measure("Record Price Days")
def _(E, c): return E.sum_int("Product Price History", "Is Record Price", c)

@measure("Price Increase Days")
def _(E, c): return E.m("Record Price Days", c.keep("Product Price History", "Ship Day No", E.allow("Product Price History", "Ship Day No", lambda u: u > 1)))

@measure("Products with Price History")
def _(E, c): return E.distinct_count("Product Price History", "Product Id", c)

@measure("Most Recent Holiday")
def _(E, c):
    v, na = E.val("Orders", "OrderDate")
    m = E.rows("Orders", c) & ~na
    if not m.any():
        return None
    d = v[m].max()
    rows = E.rows("Calendar", c.set("Calendar", "Date", E.allow_values("Calendar", "Date", [d])))
    vals = {x for x in E.t["Calendar"]["Most Recent National Holiday"].to_numpy()[rows]}
    return vals.pop() if len(vals) == 1 else None

@measure("Average Days Since Holiday")
def _(E, c):
    pos = E.fk(REL("Orders", "OrderDate"))[E.rows("Orders", c)]
    days, na = E.val("Calendar", "Days Since National Holiday")
    pos = pos[pos >= 0]
    pos = pos[~na[pos]]
    return float(days[pos].sum()) / len(pos) if len(pos) else None

@measure("Order Days")
def _(E, c):
    a, b = first_order_date(E), last_order_date(E)
    return E.count("Calendar", c.keep("Calendar", "Date", E.allow("Calendar", "Date", lambda u: (u >= a) & (u <= b))))

@measure("Orders per Day")
def _(E, c): return divide(E.m("Orders", c), E.m("Order Days", c))


# ------------------------------------------------------------------ 09 Helpers
def _selected(E, c, table, default):
    seen = E.visible_values(table, table, c)
    _, uniq = E.enc(table, table)
    return int(uniq[seen[:-1]][0]) if seen[:-1].sum() == 1 and not seen[-1] else default

@measure("Selected Price Threshold")
def _(E, c): return _selected(E, c, "Price Threshold", 0)

@measure("Selected Window Days")
def _(E, c): return _selected(E, c, "Active Window Days", 365)

@measure("Order Reference Date")
def _(E, c): return dt.date(2016, 10, 1)

@measure("Top Product Id")
def _(E, c): return top_product_id(E)

@measure("Colour Naive")
def _(E, c): return "#4A4D4E"

@measure("Colour Tuned")
def _(E, c): return "#007C92"

@measure("Colour Alert")
def _(E, c): return "#E60000"


# ------------------------------------------------------------------ 01 Narrative
@measure("Data As-Of")
def _(E, c): return "Orders to " + fmt_date(E.m("Last Order Date", c)) + "  |  Subscribers to " + fmt_date(E.m("Last Subscriber Date", c))

@measure("Headline Index Lab")
def _(E, c):
    return ("A price of " + fmt_num(E.m("Selected Price Threshold", c), "$#,##0") + " matches " + fmt_num(E.m("Lines at Price Threshold", c), "#,##0")
            + " of " + fmt_num(E.m("Order Lines", c), "#,##0") + " order lines (" + fmt_num(E.m("Price Selectivity %", c), "0.0%")
            + "); the lower this share, the more an index seek saves.")

@measure("Headline Rewrites")
def _(E, c):
    return ("Joining before aggregating turns " + fmt_num(E.m("Orders", c), "#,##0") + " orders into " + fmt_num(E.m("Join Inflation Rows", c), "#,##0")
            + " rows (" + fmt_num(E.m("Join Inflation Factor", c), "#,##0") + " times); pre-aggregation avoids it.")

@measure("Headline Subscriber Base")
def _(E, c):
    return (fmt_num(E.m("Active Subscribers", c), "#,##0") + " active subscribers at the end of the period; " + fmt_num(E.m("Subscriber Starts", c), "#,##0")
            + " starts and " + fmt_num(E.m("Subscriber Stops", c), "#,##0") + " stops within it.")

@measure("Headline Households")
def _(E, c):
    return (fmt_num(E.m("Active Households", c), "#,##0") + " households ordered in the " + fmt_num(E.m("Selected Window Days", c), "0")
            + " days to the end of the period, out of " + fmt_num(E.m("Households", c), "#,##0") + " known households.")

@measure("Headline Prices and Holidays")
def _(E, c):
    return (fmt_num(E.m("Price Increase Days", c), "#,##0") + " price increases to a new high across " + fmt_num(E.m("Products with Price History", c), "#,##0")
            + " products; orders arrive on average " + fmt_num(E.m("Average Days Since Holiday", c), "0.0") + " days after a national holiday.")

@measure("Headline Data Quality")
def _(E, c):
    return (fmt_num(E.m("Unrecognised State Orders", c), "#,##0") + " orders carry " + fmt_num(E.m("Unrecognised States", c), "#,##0")
            + " unrecognised state codes; " + fmt_num(E.m("Orders ZIP Not in Census", c), "#,##0") + " have a ZIP code not in the census and "
            + fmt_num(E.m("Orders without Customer", c), "#,##0") + " have no customer record.")


# ------------------------------------------------------------------ Phase 4: Python results (06 Benchmarks, headlines, colours)
def _median(E, t, c, ctx):
    v, na = E.val(t, c)
    x = v[E.rows(t, ctx) & ~na]
    return float(np.median(x)) if len(x) else None


def _selvalue(E, ctx, t, c):
    """SELECTEDVALUE ( t[c] ): the value when exactly one value (BLANK included) is visible."""
    seen = E.visible_values(t, c, ctx)
    _, uniq = E.enc(t, c)
    if seen.sum() != 1:
        return None
    i = int(np.flatnonzero(seen)[0])
    if i == len(uniq):
        return None
    u = uniq[i]
    return int(u) if isinstance(u, (np.integer,)) else (float(u) if isinstance(u, np.floating) else u)


def _has_one(E, ctx, t, c):
    return int(E.visible_values(t, c, ctx).sum()) == 1


def _keep(E, ctx, t, c, values):
    return ctx.keep(t, c, E.allow_values(t, c, values))


def _num_text(x):
    """Implicit number-to-text conversion in DAX concatenation (whole numbers here); BLANK becomes empty text."""
    if x is None:
        return ""
    return str(int(x)) if float(x).is_integer() else repr(float(x))


@measure("Variants Timed")
def _(E, c): return E.count("Benchmark Results", c)

@measure("Median Runtime (ms)")
def _(E, c): return _median(E, "Benchmark Results", "Median ms", c)

@measure("Naive Runtime (ms)")
def _(E, c): return E.m("Median Runtime (ms)", _keep(E, c, "Benchmark Results", "Variant Role", ["Naive form"]))

@measure("Recommended Runtime (ms)")
def _(E, c): return E.m("Median Runtime (ms)", _keep(E, c, "Benchmark Results", "Variant Role", ["Recommended form"]))

@measure("Variant Speed-up")
def _(E, c): return divide(E.m("Naive Runtime (ms)", c), E.m("Recommended Runtime (ms)", c))

@measure("Variants with Different Result")
def _(E, c): return E.m("Variants Timed", _keep(E, c, "Benchmark Results", "Result Match", ["Different result"]))

@measure("Patterns Tested")
def _(E, c): return E.count("Pattern Summary", c)

def _ps_max(E, c, col):
    if not _has_one(E, c, "Pattern Summary", "Pattern No"):
        return None
    v, na = E.val("Pattern Summary", col)
    x = v[E.rows("Pattern Summary", c) & ~na]
    return float(x.max()) if len(x) else None

@measure("Headline Speed-up")
def _(E, c): return _ps_max(E, c, "Speed-up")

@measure("Headline Speed-up CI Low")
def _(E, c): return _ps_max(E, c, "Speed-up CI Low")

@measure("Headline Speed-up CI High")
def _(E, c): return _ps_max(E, c, "Speed-up CI High")

@measure("Median Headline Speed-up")
def _(E, c): return _median(E, "Pattern Summary", "Speed-up", c)

@measure("Patterns with Large Gain")
def _(E, c): return E.m("Patterns Tested", c.keep("Pattern Summary", "Gain Class Sort", E.allow("Pattern Summary", "Gain Class Sort", lambda u: u == 1)))

@measure("Patterns with No Gain")
def _(E, c): return E.m("Patterns Tested", c.keep("Pattern Summary", "Gain Class Sort", E.allow("Pattern Summary", "Gain Class Sort", lambda u: u == 4)))

@measure("Patterns with Correctness Finding")
def _(E, c): return E.m("Patterns Tested", _keep(E, c, "Pattern Summary", "Has Correctness Finding", ["Yes"]))

@measure("Hypotheses Tested")
def _(E, c): return E.count("Hypothesis Results", c)

def _verdicts(E, c, v):
    return (E.m("Hypotheses Tested", _keep(E, c, "Hypothesis Results", "Verdict", [v])) or 0)

@measure("Hypotheses Supported")
def _(E, c): return _verdicts(E, c, "Supported")

@measure("Hypotheses Partly Supported")
def _(E, c): return _verdicts(E, c, "Partly supported")

@measure("Hypotheses Rejected")
def _(E, c): return _verdicts(E, c, "Rejected")

@measure("Hypothesis Verdict")
def _(E, c): return _selvalue(E, c, "Hypothesis Results", "Verdict")

@measure("Scaling Exponent")
def _(E, c):
    if not _has_one(E, c, "Scaling Curves", "Access Path"):
        return None
    v, na = E.val("Scaling Curves", "Scaling Exponent")
    x = v[E.rows("Scaling Curves", c) & ~na]
    return float(x.max()) if len(x) else None

@measure("Scaling Runtime (ms)")
def _(E, c): return _median(E, "Scaling Curves", "Median ms", c)

@measure("Result Value")
def _(E, c):
    v, na = E.val("Analytics Results", "Value")
    m = E.rows("Analytics Results", c) & ~na
    return float(v[m].sum()) if m.any() else None

@measure("Headline Executive")
def _(E, c):
    return ("Of " + _num_text(E.m("Patterns Tested", c)) + " SQL patterns, " + _num_text(E.m("Patterns with Large Gain", c)) + " gave a large speed-up (10x or more) and "
            + _num_text(E.m("Patterns with No Gain", c)) + " gave none; " + _num_text(E.m("Patterns with Correctness Finding", c))
            + " carry a correctness finding. Hypotheses: " + _num_text(E.m("Hypotheses Supported", c)) + " supported, "
            + _num_text(E.m("Hypotheses Partly Supported", c)) + " partly supported, " + _num_text(E.m("Hypotheses Rejected", c)) + " rejected.")

@measure("Headline Scaling")
def _(E, c):
    base = c.remove_table("Scaling Curves")
    rows_, _ = E.val("Scaling Curves", "Rows in Table")
    n = int(rows_.max())
    def at(path):
        return base.set("Scaling Curves", "Access Path", E.allow_values("Scaling Curves", "Access Path", [path]))
    scan = E.m("Scaling Runtime (ms)", at("MAX, full scan").set("Scaling Curves", "Rows in Table", E.allow_values("Scaling Curves", "Rows in Table", [n])))
    idx = E.m("Scaling Runtime (ms)", at("MAX, index edge").set("Scaling Curves", "Rows in Table", E.allow_values("Scaling Curves", "Rows in Table", [n])))
    k = E.m("Scaling Exponent", at("MAX, full scan"))
    return ("At " + fmt_num(n, "#,##0") + " rows a full scan for MAX takes " + fmt_num(scan, "#,##0") + " ms and an index lookup "
            + fmt_num(idx, "0.00") + " ms (" + fmt_num(divide(scan, idx), "#,##0") + " times faster); scan cost grows with exponent "
            + fmt_num(k, "0.00") + " (1 = linear).")

@measure("Headline Pattern")
def _(E, c):
    if not _has_one(E, c, "Pattern Summary", "Pattern No"):
        return None
    f = _selvalue(E, c, "Pattern Summary", "Correctness Finding")
    return ((_selvalue(E, c, "Pattern", "Pattern") or "") + ": recommended form " + fmt_num(E.m("Headline Speed-up", c), "#,##0.0")
            + "x the speed of the naive form (95% interval " + fmt_num(E.m("Headline Speed-up CI Low", c), "#,##0.0") + " to "
            + fmt_num(E.m("Headline Speed-up CI High", c), "#,##0.0") + "). "
            + ("No correctness finding." if f is None or f == "" else "Correctness finding: " + f))

@measure("Colour Verdict")
def _(E, c):
    return {"Supported": "#007C92", "Partly supported": "#7F8182", "Rejected": "#E60000"}.get(_selvalue(E, c, "Hypothesis Results", "Verdict"))

@measure("Colour Variant Role")
def _(E, c):
    return {"Naive form": "#4A4D4E", "Recommended form": "#007C92"}.get(_selvalue(E, c, "Benchmark Results", "Variant Role"), "#B0B2B3")

@measure("Colour Gain Class")
def _(E, c):
    return {1: "#007C92", 2: "#5FB4C3", 3: "#B0B2B3", 4: "#E60000"}.get(_selvalue(E, c, "Pattern Summary", "Gain Class Sort"))
