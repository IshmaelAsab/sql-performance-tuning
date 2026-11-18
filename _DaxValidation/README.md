# DAX validation

Proves that every DAX measure in `PBIReport` returns the value its definition implies, using only the offline files in `_Data\raw`.

**Result (17 Nov 2026, after Phase 4):** 113 of 113 measures pass; 84,637 of 84,637 cells match at 32 grains; largest absolute difference 3e-7 (on a sum of 347 million, within the relative tolerance). Phase 2 alone: 85 of 85 measures, 55,845 cells, largest difference 0.

## Files

| File | Purpose |
|---|---|
| `00_dax_validation.ipynb` | The validation, executed with outputs: catalogue, manifest check, table rebuild, scorecards, discrepancies, remediation log |
| `pipeline.py` | Rebuilds all model tables, calculated columns and calculated tables from `_Data\raw`, and the five Phase 4 tables from `_PythonNotebook\outputs` |
| `dax_engine.py` | One Python function per DAX measure, plus the filter-context engine |
| `cases.py` | The 25 test grains; parses the measure catalogue from TMDL; writes the DAX reference queries |
| `validate.py` | Compares Python with the reference, cell by cell; writes `results\` |
| `export_reference.ps1` | Runs the reference queries against the open Power BI model and writes `reference\results\` with a manifest |
| `build_notebook.py`, `run_notebook.py` | Write and execute the notebook |
| `reference\` | `measures_catalog.json/.csv`, `queries\*.dax`, `results\*.json`, `_manifest.csv`, `probes\` |
| `results\` | `summary.json`, `scorecard_by_measure.csv`, `scorecard_by_case.csv`, `coverage.csv`, `discrepancy_log.csv`, `remediation_log.csv` |

## How to rerun

Python 3.12 with pandas, numpy, pyarrow, nbformat, nbclient, ipykernel.

```
py -3.12 run_notebook.py          # re-executes the notebook from the stored reference values (about 4 minutes)
```

After any change to a measure or to the model (Power BI Desktop open on `PBIReport.pbip`, model saved):

```
py -3.12 cases.py                                              # refresh the catalogue and the reference queries
powershell -ExecutionPolicy Bypass -File export_reference.ps1  # refresh the reference values (read-only DAX queries)
py -3.12 build_notebook.py
py -3.12 run_notebook.py
```

A new measure must be added to `dax_engine.py`; the notebook fails if any model measure has no Python implementation.

## Rules

- Tolerance: `|python - dax| <= 1e-9 * max(1, |dax|)`. Text, dates and BLANK must match exactly.
- An engine error counts as a failure, never as a skip.
- Money columns are Fixed Decimal in the model and are held as integers scaled by 10,000 in Python.
- In the bcp extracts an empty field is NULL (BLANK) and a single NUL character is an empty string.
