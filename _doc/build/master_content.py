r"""Collect the facts the master document needs from the project files (no numbers typed by hand):
notebook questions, conclusions and recommendations; hypothesis and pattern results; output and data
dictionaries; file manifests; report pages; validation summary. Also draws the model and architecture diagrams.

    py -3.12 -I master_content.py      ->  _doc\build\data\content.json, _doc\build\img\*.png
"""
from __future__ import annotations
import csv, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NB = ROOT / "_PythonNotebook"
OUT = NB / "outputs"
DATA = HERE / "data"
IMG = HERE / "img"


def read_csv(p: Path):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def md_cells(nb):
    return [(i, "".join(c["source"])) for i, c in enumerate(nb["cells"]) if c["cell_type"] == "markdown"]


def section(cells, start_head, stop_heads):
    """Markdown text from the heading start_head up to any of stop_heads (heading line itself dropped)."""
    out, on = [], False
    for _, s in cells:
        for line in s.splitlines():
            if line.startswith("#"):
                h = line.lstrip("#").strip()
                if h.startswith(start_head):
                    on = True; continue
                if on and (any(h.startswith(x) for x in stop_heads) or line.startswith("# ")):
                    on = False
            if on:
                out.append(line)
        if on:
            out.append("")
    return "\n".join(out).strip()


def notebooks():
    res = []
    for p in sorted(NB.glob("[0-9][0-9]_*.ipynb")):
        nb = json.loads(p.read_text(encoding="utf-8"))
        cells = md_cells(nb)
        first = cells[0][1] if cells else ""
        title = next((l[2:].strip() for l in first.splitlines() if l.startswith("# ")), p.stem)
        q = re.search(r"\*\*Business questions?\.\*\*\s*(.+)", first)
        rec = section(cells, "Recommendations", [])
        caveat = ""
        m = re.search(r"\*\*Data caveats?\.\*\*\s*(.+)", rec, flags=re.S)
        if m:
            caveat = " ".join(m.group(1).split())
            rec = rec[:m.start()].strip()
        res.append(dict(no=int(p.name[:2]), file=p.name, title=title, question=q.group(1).strip() if q else "",
                        review=section(cells, "Review", ["Methodology"]), method=section(cells, "Methodology", ["Analysis"]),
                        conclusion=section(cells, "Conclusion", ["Recommendations"]), recommendations=rec, caveats=caveat,
                        figures=sorted(f.stem for f in (NB / "images").glob(p.name[:2] + "_*.png"))))
    return res


def report_pages():
    pages_dir = ROOT / "PBIReport.Report" / "definition" / "pages"
    order = json.loads((pages_dir / "pages.json").read_text(encoding="utf-8"))["pageOrder"]
    out = []
    for pid in order:
        pj = json.loads((pages_dir / pid / "page.json").read_text(encoding="utf-8"))
        vis = []
        for v in sorted((pages_dir / pid / "visuals").glob("*/visual.json")):
            j = json.loads(v.read_text(encoding="utf-8"))
            vt = j["visual"]["visualType"]
            title = ""
            try:
                title = j["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"].strip("'")
            except (KeyError, IndexError):
                pass
            fields = []
            for role in j["visual"].get("query", {}).get("queryState", {}).values():
                for pr in role.get("projections", []):
                    fields.append(pr["queryRef"])
            vis.append(dict(type=vt, title=title, fields=fields, y=j["position"]["y"], x=j["position"]["x"]))
        vis.sort(key=lambda v: (v["y"], v["x"]))
        out.append(dict(id=pid, name=pj["displayName"], hidden=pj.get("visibility") == "HiddenInViewMode", visuals=vis))
    return out


def diagrams(model):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    IMG.mkdir(exist_ok=True)
    RED, DARK, TEAL, GREY, LIGHT = "#E60000", "#4A4D4E", "#007C92", "#B0B2B3", "#F4F4F4"

    # ---- model diagram: fixed layout, edges from the parsed relationships
    pos = {
        "Campaigns": (0.6, 8.6), "Customers": (0.6, 6.6), "ZipCensus": (0.6, 4.6),
        "Orders": (4.2, 6.6), "OrderLines": (4.2, 3.8), "Products": (0.6, 2.4), "Product Price History": (4.2, 1.2),
        "Calendar": (8.0, 5.0), "Household Activity": (8.0, 8.4), "Subscribers": (11.6, 5.0),
        "Pattern": (11.6, 1.8), "Pattern Summary": (15.0, 3.0), "Benchmark Results": (15.0, 0.8),
        "Hypothesis Results": (15.0, 9.0), "Analytics Results": (15.0, 7.6), "Scaling Curves": (15.0, 6.2),
        "Price Threshold": (11.6, 9.0), "Active Window Days": (11.6, 7.8), "_Measures": (8.0, 1.2),
    }
    kind = {t["name"]: ("csv" if t["source"].startswith("CSV") else "dax" if t["source"].startswith("DAX") else "sql") for t in model["tables"]}
    colour = {"sql": DARK, "dax": TEAL, "csv": RED}
    fig, ax = plt.subplots(figsize=(16, 9.6), dpi=150)
    ax.set_xlim(-0.4, 18.0); ax.set_ylim(-0.4, 10.0); ax.axis("off")
    bw, bh = 2.7, 0.8
    centre = {n: (x + bw / 2, y + bh / 2) for n, (x, y) in pos.items()}
    for r in model["relationships"]:
        a, b = centre[r["fromTable"]], centre[r["toTable"]]
        style = "-" if r["active"] else "--"
        col = RED if r["crossFilter"] == "bothDirections" else GREY
        ax.plot([a[0], b[0]], [a[1], b[1]], style, color=col, lw=1.6 if r["active"] else 1.1, zorder=1)
    for n, (x, y) in pos.items():
        k = kind.get(n, "dax")
        ax.add_patch(FancyBboxPatch((x, y), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.12", fc="white", ec=colour[k], lw=2, zorder=2))
        ax.add_patch(FancyBboxPatch((x, y + bh - 0.16), bw, 0.16, boxstyle="square,pad=0", fc=colour[k], ec=colour[k], zorder=3))
        t = next(t for t in model["tables"] if t["name"] == n)
        ax.text(x + bw / 2, y + 0.36, n, ha="center", va="center", fontsize=10, fontweight="bold", color="#25282B", zorder=4)
        sub = f"{len(t['columns'])} column{'s' if len(t['columns']) != 1 else ''}" + (f", {len(t['measures'])} measures" if t["measures"] else "")
        ax.text(x + bw / 2, y + 0.12, sub, ha="center", va="center", fontsize=7.5, color="#4A4D4E", zorder=4)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=DARK, lw=6, label="Imported source table (offline extract)"),
               Line2D([], [], color=TEAL, lw=6, label="DAX calculated / helper table"),
               Line2D([], [], color=RED, lw=6, label="Python result table (CSV)"),
               Line2D([], [], color=GREY, lw=1.6, label="Relationship, many-to-one, single direction"),
               Line2D([], [], color=GREY, lw=1.1, ls="--", label="Inactive relationship (used by USERELATIONSHIP)"),
               Line2D([], [], color=RED, lw=1.6, label="One-to-one, filters both directions")]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.06), ncol=3, frameon=False, fontsize=9)
    fig.savefig(IMG / "model_diagram.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # ---- architecture / lineage diagram (three rows; arrows never cross a box)
    fig, ax = plt.subplots(figsize=(16, 8.2), dpi=150)
    ax.set_xlim(0, 16); ax.set_ylim(0.4, 8.6); ax.axis("off")
    W_, H_ = 3.2, 1.5
    boxes = {
        "raw": (0.2, 2.4, DARK, "Offline extracts", "_Data\\raw\n9 TSV files + manifest"),
        "model": (4.0, 4.0, DARK, "Semantic model", "PBIReport.SemanticModel\n19 tables, 113 measures"),
        "nb": (4.0, 0.8, TEAL, "Python notebooks", "_PythonNotebook\n14 notebooks, 2 engines"),
        "csv": (8.4, 0.8, RED, "Result exports", "outputs\\*.csv\n5 tables + manifests"),
        "val": (8.4, 6.6, TEAL, "DAX validation", "_DaxValidation\n113 measures re-computed"),
        "rep": (12.6, 4.0, RED, "Leadership report", "PBIReport.Report\n10 pages + drill-through"),
    }
    for k, (x, y, c, t, s_) in boxes.items():
        ax.add_patch(FancyBboxPatch((x, y), W_, H_, boxstyle="round,pad=0.03,rounding_size=0.15", fc="white", ec=c, lw=2.2))
        ax.add_patch(FancyBboxPatch((x, y + H_ - 0.32), W_, 0.32, boxstyle="square,pad=0", fc=c, ec=c))
        ax.text(x + W_ / 2, y + H_ - 0.16, t, ha="center", va="center", color="white", fontsize=11, fontweight="bold")
        ax.text(x + W_ / 2, y + (H_ - 0.32) / 2, s_, ha="center", va="center", color="#25282B", fontsize=9.5)
    def arrow(a, b, lab="", dx=0, dy=0.2, ls="-"):
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.6, ls=ls))
        if lab:
            ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, lab, ha="center", fontsize=9, color="#4A4D4E", bbox=dict(fc="white", ec="none", pad=1.5))
    arrow((3.4, 3.6), (4.0, 4.6), "imported once", dx=-0.9, dy=0.0)
    arrow((3.4, 2.7), (4.0, 1.7), "read offline", dx=-0.9, dy=-0.1)
    arrow((7.2, 1.55), (8.4, 1.55), "export")
    arrow((9.2, 2.3), (7.2, 4.0), "CSV via folder\nparameter", dx=0.9, dy=-0.1)
    arrow((6.6, 5.5), (8.4, 7.0), "reference\nvalues", dx=-0.9, dy=0.1)
    arrow((7.2, 4.75), (12.6, 4.75), "measures feed every visual")
    ax.plot([1.8, 1.8, 8.4], [3.9, 7.35, 7.35], ls="--", color=GREY, lw=1.4)
    ax.annotate("", xy=(8.4, 7.35), xytext=(8.0, 7.35), arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.4))
    ax.text(4.6, 7.55, "raw files rebuilt independently in Python", ha="center", fontsize=9, color="#4A4D4E")
    fig.savefig(IMG / "architecture.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    model = json.loads((DATA / "model.json").read_text(encoding="utf-8"))
    val = json.loads((ROOT / "_DaxValidation" / "results" / "summary.json").read_text(encoding="utf-8"))
    content = dict(
        notebooks=notebooks(),
        hypotheses=read_csv(OUT / "hypothesis_results.csv"),
        patterns=read_csv(OUT / "pattern_summary.csv"),
        output_dictionary=read_csv(OUT / "output_dictionary.csv"),
        data_dictionary=read_csv(OUT / "data_dictionary.csv"),
        manifest_raw=read_csv(ROOT / "_Data" / "raw" / "_manifest.csv"),
        manifest_outputs=read_csv(OUT / "_manifest.csv"),
        manifest_images=read_csv(NB / "images" / "_manifest.csv"),
        environment=json.loads((OUT / "environment.json").read_text(encoding="utf-8")),
        validation=val,
        remediation=read_csv(ROOT / "_DaxValidation" / "results" / "remediation_log.csv"),
        benchmark=dict(variants=len(read_csv(OUT / "benchmark_results.csv")), runs=len(read_csv(OUT / "benchmark_runs.csv"))),
        report_pages=report_pages(),
    )
    (DATA / "content.json").write_text(json.dumps(content, indent=1), encoding="utf-8")
    diagrams(model)
    print("notebooks", len(content["notebooks"]), "hypotheses", len(content["hypotheses"]), "patterns", len(content["patterns"]),
          "pages", len(content["report_pages"]), "validation keys", list(val)[:8])
    for n in content["notebooks"]:
        print(n["no"], n["title"][:50], "| q", len(n["question"]), "concl", len(n["conclusion"]), "rec", len(n["recommendations"]), "cav", len(n["caveats"]), n["figures"])


if __name__ == "__main__":
    main()
