"""Statistics used across the notebooks. Every function is deterministic for a given seed."""
from __future__ import annotations
import math
import numpy as np
from . import config as C


def rng(offset=0):
    return np.random.default_rng(C.SEED + offset)


def bootstrap_ratio(a, b, n=None):
    """Ratio of medians a/b with a percentile bootstrap 95% interval (independent resampling of the runs)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = rng()
    n = n or C.BOOT
    ra = np.median(r.choice(a, (n, len(a))), axis=1)
    rb = np.median(r.choice(b, (n, len(b))), axis=1)
    lo, hi = np.percentile(ra / rb, [2.5, 97.5])
    return float(np.median(a) / np.median(b)), float(lo), float(hi)


def loglog_fit(n, t, n_boot=2000):
    """Least-squares fit of log(t) = a + k log(n). Returns slope k, its bootstrap 95% interval, intercept and R2."""
    x, y = np.log(np.asarray(n, float)), np.log(np.asarray(t, float))
    k, a = np.polyfit(x, y, 1)
    pred = a + k * x
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum() if len(x) > 2 and y.var() > 0 else float("nan")
    r = rng(1)
    groups = [np.flatnonzero(x == v) for v in np.unique(x)]       # resample runs within each table size
    ks = []
    for _ in range(n_boot):
        xs, ys = [], []
        for g in groups:
            pick = r.choice(g, len(g))
            xs.append(x[g[0]]); ys.append(np.median(y[pick]))
        ks.append(np.polyfit(xs, ys, 1)[0])
    lo, hi = np.percentile(ks, [2.5, 97.5])
    return dict(slope=float(k), ci_low=float(lo), ci_high=float(hi), intercept=float(a), r2=float(r2))


def proportion_ci(k, n, z=1.96):
    """Normal-approximation interval, as in the reference query."""
    p = k / n
    se = math.sqrt(p * (1 - p) / n)
    return p, se, p - z * se, p + z * se


def wilson_ci(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def two_prop_z(k1, n1, k2, n2):
    """Two-sided z-test for a difference in proportions. Returns (difference, z, p-value)."""
    from scipy.stats import norm
    p1, p2 = k1 / n1, k2 / n2
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return p1 - p2, float("nan"), float("nan")
    z = (p1 - p2) / se
    return p1 - p2, z, float(2 * norm.sf(abs(z)))


def cohen_h(p1, p2):
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))


def holm(pvals):
    """Holm step-down adjusted p-values."""
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(p) - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def gini(x):
    x = np.sort(np.asarray(x, float))
    x = x[x >= 0]
    if x.sum() == 0:
        return float("nan")
    n = len(x)
    return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))


def lorenz(x, points=101):
    x = np.sort(np.asarray(x, float))
    cum = np.concatenate([[0], np.cumsum(x)]) / x.sum()
    pos = np.linspace(0, 1, len(cum))
    grid = np.linspace(0, 1, points)
    return grid, np.interp(grid, pos, cum)
