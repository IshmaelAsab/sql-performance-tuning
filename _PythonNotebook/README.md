# SQL performance tuning: Python analytics notebooks

Fourteen notebooks that run the 17 SQL code patterns of the reference chapter against the offline data, measure the naive form against the recommended form, and test the 13 hypotheses of the solution plan. Nothing here connects to a database.

## How performance is measured without the database

The offline files in `..\_Data\raw` are loaded into two embedded engines:

| Engine | Role |
|---|---|
| **SQLite** | Row store with B-tree indexes: scans versus seeks, index design, correlated subqueries executed row by row |
| **DuckDB** | Columnar, vectorised, parallel: the analytical-engine comparison |

Neither is SQL Server. Absolute timings do not transfer; ratios, growth rates, plan shapes and correctness findings do.

**Protocol.** One warm-up run, then 7 timed runs (3 for a variant slower than 4 seconds); each run fetches the whole result; median and interquartile range are reported and every run is kept. A naive/recommended pair is compared only after an order-independent result-equivalence check. Speed-ups carry bootstrap 95% intervals. Hypothesis decision rules were fixed in the plan before any measurement; verdicts are computed in code.

## Notebooks

| # | Notebook | Code patterns | Hypotheses |
|---|---|---|---|
| 01 | data_preparation | - | reconciliation to Power BI |
| 02 | method_crosschecks | - | method checks M1-M4 |
| 03 | scaling_access_paths | 1 | H1 |
| 04 | engine_differences_cte | 2 | H2 |
| 05 | performance_101 | 3 | H3 |
| 06 | index_basics_ordering | 4, 5 | H4 |
| 07 | sargability_thrashing | 6 | H5 |
| 08 | composite_indexes_joins | 7, 8 | H6, H12 |
| 09 | or_rewrites | 9 | H7 |
| 10 | antijoin_inflation_absence | 10, 11, 12 | H8, H9 |
| 11 | window_shares | 13 | checks W1-W2 |
| 12 | active_base_events | 14, 15 | H10 |
| 13 | price_records_holidays | 16, 17 | H11, H13 |
| 14 | consolidated_exports | - | export checks X1-X4 |

Every notebook follows: Introduction and hypotheses, Review, Methodology, Analysis, Conclusion, Recommendations, with a data-caveats paragraph.

## Folders

| Path | Contents |
|---|---|
| `sqlperf\` | Shared library: `config`, `io` (ingest, parquet, databases, manifests), `engines` (connections, plans, dialect), `bench` (timing, equivalence, collector), `stats`, `viz` |
| `_Data\` | Generated: typed parquet layers, three event tables, `sqlbook.sqlite`, `sqlbook.duckdb`, `_manifest.csv` |
| `outputs\` | Generated: per-notebook `bench_NN`, `runs_NN`, `hyp_NN`, `results_NN`; the hand-over files below; dictionaries; `_manifest.csv` |
| `images\` | Generated figures, named with the notebook number; `_manifest.csv` |
| `_build\` | Notebook sources as plain Python (`nbNN.py`) and `build_all.py`, which rewrites the `.ipynb` files |

**Hand-over files for Power BI (Phase 4):** `benchmark_results.csv`, `pattern_summary.csv`, `hypothesis_results.csv`, `analytics_results.csv`, `scaling_curves.csv` (plus `benchmark_runs.csv` with the individual runs).

## How to run

Python 3.12 with the packages in `requirements.txt` (the delivered run used the machine's existing installation; nothing was installed).

```
py -3.12 run_notebooks.py --clean            # delete generated files, run all 14 notebooks and record new timings (about 25 minutes)
py -3.12 run_notebooks.py --clean --replay   # re-execute everything with the recorded timings: identical numbers
py -3.12 run_notebooks.py 6 7         # run selected notebooks (01 must have run first)
py -3.12 _build/build_all.py          # rewrite the notebooks from _build\nbNN.py after editing a source
```

Every timing is logged to `outputs	imings_NN.json`. In replay mode each notebook re-runs all queries, equivalence checks, plans, statistics and figures but takes its timings from that log, and fails if the sequence of timed statements has changed. The delivered notebooks come from one recorded run, re-executed in replay mode after the text and figures were reviewed.

`run_notebooks.py` uses the interpreter that runs it as the kernel, runs each notebook in a fresh process and exits with an error if any cell fails. Each notebook collects every warning raised by its cells or the shared library and fails if there is one.

## Standards

* Fixed seed (42) for sampling, bootstrap and permutation tests.
* Shared functions live only in `sqlperf`.
* Figures: Okabe-Ito colour-blind-safe palette (orange = naive form, blue = recommended form), one value axis, direct labels for up to four series, automatic check for missing titles, unlabeled axes, overflowing titles and overlapping labels before saving.
* Exports: UTF-8 CSV, ISO dates, manifests with row counts and SHA-256.
* Indexes are created inside the notebook that needs them and dropped at its end; the SQLite database is left without indexes.

## Deviations and limits

* `WITH TIES`, `TOP` and `DATEADD` do not exist in the embedded engines; the equivalent forms are used and noted in the notebooks.
* The naive 223-million-row state join is timed in full on DuckDB and extrapolated from 5%, 10% and 20% samples on SQLite.
* Record-price days (pattern 16) are timed on 40% of products in SQLite, because the correlated form takes minutes per run on the full table.
* Timings come from one laptop (4 logical CPUs) with other programs running. Verdicts close to a threshold (H2's CTE part, H6) changed between development runs; the notebooks flag them.
* A new recorded run will produce slightly different numbers; the text of the notebooks then needs checking again before it is trusted.
