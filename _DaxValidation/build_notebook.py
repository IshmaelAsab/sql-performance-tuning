"""Writes 00_dax_validation.ipynb (without outputs). Run run_notebook.py afterwards to execute it."""
from pathlib import Path
import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = []

cells.append(md("""# 00 DAX validation

**Goal.** Prove, from the raw offline files alone, that every DAX measure in the Power BI model calculates what it is meant to.

**Method.**
1. The model's measures (113 after Phase 4) are read from the saved TMDL files into a catalogue.
2. Each measure is evaluated in Power BI at 32 reporting grains (totals, time, geography, product, subscriber, parameter and entity samples). These reference values are stored in `reference\\results\\` with a checksum manifest.
3. `pipeline.py` rebuilds every model table, calculated column and calculated table from `_Data\\raw`.
4. `dax_engine.py` re-implements every measure in Python, including the DAX behaviours that matter (filter propagation, the blank row, BLANK arithmetic, fixed-decimal rounding, `USERELATIONSHIP`, `KEEPFILTERS`).
5. Every cell (one measure in one filter context) is compared. Numbers must agree within `1e-9` relative to the larger of 1 and the DAX value; text, dates and BLANK must match exactly.

Nothing in this notebook connects to a database. Power BI is not needed to run it: the reference values are files."""))

cells.append(md("## 1. Measure catalogue (parsed from the saved model)"))
cells.append(code("""import json, hashlib, warnings
import pandas as pd
from pathlib import Path
import pipeline, validate
from cases import CASES, parse_measures
from dax_engine import MEASURES
pd.set_option("display.max_rows", 200, "display.max_colwidth", 90, "display.width", 200)

catalog = pd.DataFrame(parse_measures())
print(len(catalog), "measures in the model;", len(MEASURES), "implemented in Python")
catalog.groupby("displayFolder").size().rename("measures").to_frame()"""))

cells.append(md("## 2. Reference values and integrity manifest\n\nEach reference file's SHA-256 is recomputed and compared with the manifest written at export time."))
cells.append(code("""ref = Path("reference")
man = pd.read_csv(ref / "_manifest.csv", encoding="utf-8-sig")
man["sha256_now"] = [hashlib.sha256((ref / f).read_bytes()).hexdigest().upper() for f in man["file"]]
man["intact"] = man["sha256"] == man["sha256_now"]
assert man["intact"].all(), "a reference file changed after export"
titles = {c["id"]: c["title"] for c in CASES}
man.assign(grain=man["case"].map(titles))[["case", "grain", "rows", "columns", "intact"]]"""))

cells.append(md("## 3. Rebuild the model tables from the offline files\n\nRow counts must equal the model's; order revenue must equal line revenue."))
cells.append(code("""with warnings.catch_warnings():
    warnings.simplefilter("error")          # any warning during the rebuild or the measures fails the run
    df, catalog_list, missing, extra, tables = validate.run(verbose=False)
rows = pd.DataFrame([(k, len(v), pipeline.EXPECTED_ROWS.get(k)) for k, v in tables.items() if k in pipeline.EXPECTED_ROWS],
                    columns=["table", "rows_python", "rows_model"])
rows["match"] = rows["rows_python"] == rows["rows_model"]
assert rows["match"].all()
rev_o = tables["Orders"]["TotalPrice"].sum() / pipeline.SCALE
rev_l = tables["OrderLines"]["TotalPrice"].sum() / pipeline.SCALE
print(f"Order revenue {rev_o:,.2f} | line revenue {rev_l:,.2f}")
assert rev_o == rev_l == 13708896.30
rows"""))

cells.append(md("## 4. Reconciliation scorecard"))
cells.append(code("""by_m, by_c, summary = validate.write_results(df, catalog_list, missing, extra)
print(json.dumps({k: v for k, v in summary.items() if k != "python_only_measures"}, indent=1))
assert not missing, f"measures without a Python implementation: {missing}"
by_c.assign(grain=by_c["case"].map(titles))[["case", "grain", "cells", "passed", "failed"]]"""))
cells.append(code("""by_m[["folder", "measure", "cells", "non_blank_cells", "passed", "failed", "max_abs_diff", "status"]]"""))

cells.append(md("## 5. Discrepancies\n\nEvery cell that does not match is listed here and written to `results\\discrepancy_log.csv`."))
cells.append(code("""bad = df[~df["passed"]]
print(len(bad), "discrepancies")
bad.head(50)"""))

cells.append(md("## 6. A few headline values, DAX next to Python"))
cells.append(code("""show = ["Orders", "Order Revenue", "Average Order Value", "Free Line %", "Join Inflation Rows", "Unrecognised States",
        "States without Top Product", "Holiday Ship-or-Bill Lines", "Active Subscribers", "Active Subscribers (Scan Method)",
        "Active Households", "Active Households 365 (Event Method)", "Stop Rate", "Record Price Days", "Price Increase Days"]
t = df[(df["case"] == "G01_total") & df["measure"].isin(show)].set_index("measure").loc[show, ["dax", "python", "passed"]]
t"""))

cells.append(md("## 7. Remediation log\n\nDefects found while reconciling, how each was classified, and what was changed."))
cells.append(code("""rem = pd.read_csv("results/remediation_log.csv")
rem"""))

cells.append(md("""## 8. DAX behaviours the Python engine reproduces

| Behaviour | Where it matters |
|---|---|
| Filters flow from the one side to the many side of active relationships only | every measure sliced by Calendar, Products, Customers, Campaigns, ZipCensus |
| The one side gets a blank row for unmatched keys; `COUNTROWS` of the dimension ignores it, `VALUES` shows it, `DISTINCTCOUNT` does not count it | Orders without Customer, Orders ZIP Not in Census, Households, the blank census-state and blank-gender groups |
| A one-to-one relationship with filtering in both directions passes filters both ways (modelled as two paths) | Pattern and Pattern Summary |
| `USERELATIONSHIP` activates an inactive relationship and takes precedence over an indirect active path to the same table | Subscriber Starts and Stops, Household Exits, Holiday Ship-or-Bill Lines |
| A `CALCULATE` filter replaces the filter on its column; `KEEPFILTERS` intersects | price predicates, Holiday type, ZIP Codes in Order States (`TREATAS`), Top Product |
| BLANK is treated as 0 or as earlier than any date in comparisons | blank start and stop dates (the reason for Has Valid Dates) |
| Aggregations over no rows return BLANK; BLANK propagates through multiplication, `DIVIDE` and `SQRT` | Stop Rate Std Error and the confidence bounds, differences such as Net Subscriber Change |
| Fixed Decimal results keep 4 decimals, rounded half away from zero | Average Order Value, average unit prices |
| `TOPN` returns ties | Top-2 Price Lines with Ties |
| `FORMAT` of BLANK is an empty string | headline texts in empty contexts |
| Text comparison ignores case | state, city and product-group predicates |"""))

cells.append(md("## 9. Conclusion"))
cells.append(code("""ok = summary["cells_failed"] == 0 and summary["measures_passing"] == summary["measures_in_model"]
print(f"{summary['measures_passing']} of {summary['measures_in_model']} measures pass; "
      f"{summary['cells_passed']:,} of {summary['cells']:,} cells match; largest numeric difference {summary['max_abs_diff']:.3g}.")
print("RESULT:", "PASS - every DAX measure is reproduced from the raw data" if ok else "FAIL - see the discrepancy log")
assert ok"""))

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}})
nbf.write(nb, Path(__file__).resolve().parent / "00_dax_validation.ipynb")
print("notebook written")
