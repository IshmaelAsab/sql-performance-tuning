"""Chart helpers: one value axis, colour-blind-safe palette, direct labels for up to four series,
and an automatic check that nothing is clipped or missing before a figure is saved."""
from __future__ import annotations
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from . import config as C

matplotlib.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 160, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.6,
    "axes.axisbelow": True, "legend.frameon": False, "figure.autolayout": False,
})


def ms(v):
    if v >= 10000:
        return f"{v/1000:,.0f} s"
    if v >= 1000:
        return f"{v/1000:,.1f} s"
    if v >= 10:
        return f"{v:,.0f} ms"
    return f"{v:,.2f} ms"


def _title(ax):
    return ax.get_title(loc="left") or ax.get_title() or ax.get_title(loc="right")


def check(fig):
    """Raise if a figure has no title, an unlabeled value axis, a title wider than the canvas, or overlapping data labels.
    (Figures are saved with a tight bounding box, so text cannot be cut off; overlap and overflow are the real risks.)"""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    fb = fig.get_window_extent(r)
    problems = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        if not _title(ax) and not fig._suptitle:
            problems.append("missing title")
        if not (ax.get_xlabel() or ax.get_ylabel()):
            problems.append("no axis label")
        if ax.get_window_extent(r).width < 0.33 * fb.width:
            problems.append("plot area squeezed by long labels")
        for lab in (ax.xaxis.label, ax.yaxis.label):
            b = lab.get_window_extent(r)
            if lab.get_text() and (b.x0 < fb.x0 - 2 or b.x1 > fb.x1 + 2 or b.y0 < fb.y0 - 2 or b.y1 > fb.y1 + 2):
                problems.append("axis label runs off the figure")
        if ax.title.get_window_extent(r).x1 > fb.x1 + 2 or ax._left_title.get_window_extent(r).x1 > fb.x1 + 2:
            problems.append("title wider than the figure")
        boxes = [(t.get_text(), t.get_window_extent(r)) for t in ax.texts if t.get_visible() and t.get_text().strip()]
        leg = ax.get_legend()
        if leg is not None:
            lb = leg.get_window_extent(r)
            for txt, b in boxes:
                if lb.overlaps(b):
                    problems.append(f"legend covers label {txt[:25]!r}")
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                if boxes[i][1].overlaps(boxes[j][1]):
                    problems.append(f"overlapping labels: {boxes[i][0][:25]!r} / {boxes[j][0][:25]!r}")
    if problems:
        raise AssertionError("figure check failed: " + "; ".join(sorted(set(problems))))


def save(fig, name):
    """Tight layout, check, save to images\\<name>.png and return the figure for display."""
    import textwrap
    import warnings
    warnings.filterwarnings("ignore", message="Tight layout not applied")   # layout is retried below until the title fits
    originals = [(ax, loc, ax.get_title(loc=loc).replace(chr(10), " ")) for ax in fig.axes for loc in ("left", "center") if ax.get_title(loc=loc)]
    for width in (70, 60, 52, 44, 38, 32):       # wrap titles until they fit inside the canvas
        for ax, loc, text in originals:
            ax.set_title(chr(10).join(textwrap.wrap(text, width)), loc=loc)
        fig.tight_layout()
        fig.canvas.draw()
        r = fig.canvas.get_renderer(); edge = fig.get_window_extent(r).x1
        if all(max(ax.title.get_window_extent(r).x1, ax._left_title.get_window_extent(r).x1) <= edge for ax, _, _ in originals):
            break
    else:                                        # very long axis labels: put the title across the whole figure instead
        for ax, loc, text in originals:
            ax.set_title("", loc=loc)
        fig.suptitle(chr(10).join(textwrap.wrap(originals[0][2], 90)), x=0.01, ha="left", fontsize=12, fontweight="bold")
        fig.tight_layout()
    check(fig)
    path = C.IMG / f"{name}.png"
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    from IPython.display import Image, display
    display(Image(filename=str(path), width=820))
    return path


def _wrap_label(text, width=56):
    import textwrap
    text = str(text)
    if len(text) > width and ": " in text:                 # break after an "Engine: " prefix first
        head, tail = text.split(": ", 1)
        return head + ":" + chr(10) + chr(10).join(textwrap.wrap(tail, width))
    return chr(10).join(textwrap.wrap(text, width))


def bars(df, title, label_col="variant", value_col="median_ms", role_col="variant_type", err_col="iqr_ms", xlabel=None, log=True, fmt=ms, note=None):
    """One row per variant, coloured by role (naive / tuned / alt), value written at the end.

    On a log scale bar length has no meaning, so log charts are drawn as dots on a line from the axis (a dot plot);
    linear charts use ordinary bars from zero. Rows whose label contains "[extrapolated]" are drawn hollow."""
    d = df.reset_index(drop=True).copy()
    extrap = d[label_col].astype(str).str.contains("[extrapolated]", regex=False).to_numpy()
    d[label_col] = [_wrap_label(str(v).replace(" [extrapolated]", "")) for v in d[label_col]]
    two_line = any(chr(10) in v for v in d[label_col])
    fig, ax = plt.subplots(figsize=(9.2, (0.62 if two_line else 0.5) * len(d) + 1.9))
    y = np.arange(len(d))[::-1]
    cols = [C.ROLE_COLOUR.get(r, C.OKABE["grey"]) for r in d[role_col]] if role_col in d else [C.OKABE["sky"]] * len(d)
    v = d[value_col].to_numpy(float)
    if log:
        ax.set_xscale("log")
        x0 = 10 ** np.floor(np.log10(v.min() / 1.5))
        ax.set_xlim(x0, v.max() * (14 if extrap.any() else 4))
        for yi, vi, c, ex in zip(y, v, cols, extrap):
            ax.hlines(yi, x0, vi, color=c, lw=2.2, alpha=0.45, linestyles=":" if ex else "-")
            ax.plot(vi, yi, "o", ms=9, color=c, mfc="white" if ex else c, mew=2)
        xlabel = xlabel or "Median runtime, ms (log scale)"
    else:
        ax.barh(y, v, color=cols, height=0.62)
        ax.set_xlim(0, v.max() * 1.22)
        xlabel = xlabel or "Median runtime (ms)"
    for yi, vi, ex in zip(y, v, extrap):
        ax.annotate(fmt(vi) + ("  (extrapolated)" if ex else ""), (vi, yi), xytext=(9, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(y); ax.set_yticklabels(d[label_col]); ax.set_ylim(-0.7, len(d) - 0.3)
    ax.set_xlabel(xlabel); ax.set_title(title, loc="left")
    ax.grid(axis="y", visible=False)
    if role_col in d:
        present = set(d[role_col])
        roles = [r for r in ("naive", "tuned", "alt") if r in present]
        names = dict(naive="naive form", tuned="recommended form", alt="alternative")
        handles = [plt.Line2D([], [], marker="o", ls="", ms=8, color=C.ROLE_COLOUR[r]) if log else plt.Rectangle((0, 0), 1, 1, color=C.ROLE_COLOUR[r]) for r in roles]
        labels_ = [names[r] for r in roles]
        if log and extrap.any():
            handles.append(plt.Line2D([], [], marker="o", ls="", ms=8, mfc="white", color=C.OKABE["grey"])); labels_.append("extrapolated")
        if len(handles) > 1:
            lo_, hi_ = ax.get_xlim()
            mid = np.sqrt(lo_ * hi_) if log else (lo_ + hi_) / 2
            bottom_busy = (v[-2:] > mid * 0.5).any() or extrap[-2:].any()      # last rows are drawn at the bottom
            ax.legend(handles, labels_, loc="upper right" if bottom_busy else "lower right", fontsize=8, ncol=len(roles), frameon=True, framealpha=0.9)
    if note:
        fig.text(0.01, 0.005, note, fontsize=8, color="#555555")
        fig.subplots_adjust(bottom=0.2)
    return fig


def lines(series: dict, title, xlabel, ylabel, logx=False, logy=False, markers=True, yfmt=None, direct=True, figsize=(8.2, 4.4), styles=None):
    """Line chart. series = {label: (x, y)}. Up to four series are labelled at their last point; more use a legend."""
    fig, ax = plt.subplots(figsize=figsize)
    labels = list(series)
    series = {k: (np.asarray(v[0]), np.asarray(v[1])) for k, v in series.items()}
    for i, lab in enumerate(labels):
        x, y = series[lab]
        st = (styles or {}).get(lab, {})
        ax.plot(x, y, marker=st.get("marker", "o") if markers else None, ms=4, lw=1.8, color=st.get("color", C.SERIES[i % len(C.SERIES)]), ls=st.get("ls", "-"), label=lab, zorder=10 - i)
    if logx:
        ax.set_xscale("log")
    if logy:
        ax.set_yscale("log")
        ys = np.concatenate([series[l][1] for l in labels]); ys = ys[ys > 0]
        if len(ys) and np.log10(ys.max() / ys.min()) < 2:
            ax.yaxis.set_minor_formatter(matplotlib.ticker.LogFormatterSciNotation(labelOnlyBase=False, minor_thresholds=(2, 0.5)))
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel); ax.set_title(title, loc="left")
    if yfmt:
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: yfmt(v)))
    if direct and len(labels) <= 4:
        fig.canvas.draw()
        ends = sorted(((series[l][1][-1], l, i) for i, l in enumerate(labels)), key=lambda t: t[0])
        ax.margins(x=0.02)
        xmax = max(np.max(series[l][0]) for l in labels)
        ys = _spread([ax.transData.transform((0, e[0]))[1] for e in ends], 19)
        for (yv, lab, i), ypix in zip(ends, ys):
            ydata = ax.transData.inverted().transform((0, ypix))[1]
            ax.annotate(lab, xy=(xmax, ydata), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9,
                        color=(styles or {}).get(lab, {}).get("color", C.SERIES[i % len(C.SERIES)]), annotation_clip=False)
        fig.subplots_adjust(right=0.78)
    else:
        ax.legend(fontsize=8, loc="best")
    return fig


def _spread(pix, gap):
    out = []
    for p in pix:
        out.append(p if not out or p - out[-1] >= gap else out[-1] + gap)
    return out


def heat(matrix, row_labels, col_labels, title, fmt=ms, cbar_label="Median runtime", log=True, figsize=None):
    """Annotated heat map on a single sequential scale (blue = fast, light = slow)."""
    m = np.asarray(matrix, float)
    fig, ax = plt.subplots(figsize=figsize or (1.6 * len(col_labels) + 3.2, 0.5 * len(row_labels) + 1.8))
    norm = matplotlib.colors.LogNorm(vmin=np.nanmin(m), vmax=np.nanmax(m)) if log else None
    im = ax.imshow(m, cmap="Blues_r", norm=norm, aspect="auto")
    mid = np.sqrt(np.nanmin(m) * np.nanmax(m)) if log else (np.nanmin(m) + np.nanmax(m)) / 2
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            if not np.isnan(m[i, j]):
                ax.text(j, i, fmt(m[i, j]), ha="center", va="center", fontsize=8.5, color="white" if m[i, j] < mid else "black")
    ax.set_xticks(range(len(col_labels))); ax.set_xticklabels(col_labels)
    ax.set_yticks(range(len(row_labels))); ax.set_yticklabels(row_labels)
    ax.set_xlabel("Index design (cell = " + cbar_label.lower() + ")"); ax.set_title(title, loc="left"); ax.grid(False)
    return fig
