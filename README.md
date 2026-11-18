# SQL Performance Tuning

**An evidence-based answer to a question usually settled by opinion: which SQL practices are actually worth the effort?**

This project takes 17 common SQL code patterns, measures each naive and recommended form on real retail and subscriber data, and checks that every faster form still returns the same answer. It turns the results into query standards, index priorities and a leadership report.

The work is delivered in three parts: a validated **Power BI** semantic model and report, **Python** analytics notebooks, and **Word/PDF** documentation.

![Executive summary page of the leadership report](_doc/build/img/report/executive.png)

---

## Contents

- [Problem statement](#problem-statement)
- [Key findings](#key-findings)
- [Solution overview](#solution-overview)
- [The leadership report](#the-leadership-report)
- [Python analytics](#python-analytics)
- [How trust is established](#how-trust-is-established)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Documentation](#documentation)
- [Limitations](#limitations)

---

## Problem statement

Every report, dashboard and model depends on queries. Query performance is often managed by habits like "avoid OR", "indexes are good" and "CTEs are slow". Relying on habit has three costs:

| Cost | Example from this data |
|---|---|
| **Slow queries** delay decisions and raise platform cost | Joining 192,983 orders to ZIP codes on state builds **223,242,930** intermediate rows before reporting one number |
| **Wrong-but-fast queries** go unnoticed | That same join inflates order counts about **1,157 times**; `NOT IN` against a list containing one `NULL` silently returns **no rows** |
| **No basis for investment** | Without measured gains there is no way to rank index work, rewrites or platform changes |

**Goal:** measure the 17 practices on our own data, prove each faster form returns the same answer, find the thresholds that turn evidence into policy, and present the results to leadership in a report that needs no SQL to read.

---

## Key findings

| | |
|---|---|
| **8 of 17** patterns gave a large speed-up (10x or more) | Up to **12,759x**, for maintaining a daily event table for active subscribers instead of counting from the calendar |
| **6 of 17** gave no gain | Rewriting `OR`, CTE vs inline form, and window carry-forward did not pay on this platform |
| **7 of 17** carry a correctness finding | A rewrite that looks equivalent but changes the number |
| **13 hypotheses** with rules fixed before measurement | 4 supported, 6 partly supported, 3 rejected |
| **Index break-even** | Indexes stopped paying once a filter kept about **18%** of rows |
| **Engines differ more than queries** | The same SQL ran **7x to 82x** faster on the columnar engine |

![Pattern scorecard: speed-up of the recommended form with 95% intervals](_PythonNotebook/images/14_pattern_scorecard.png)

**What it means for decisions**

1. **Correctness rules come first:**
   - reconcile every joined count to its base table;
   - use `NOT EXISTS`, never `NOT IN`, against a nullable column;
   - test what a "redundant" join removes.
2. **Fund indexes only for selective, sargable or ordered access.** Never wrap an indexed column in a function; doing so cost up to 245x here.
3. **Keep maintained event tables** for active-base reporting.
4. **Re-benchmark on the production platform** before turning any rule of thumb into a standard.

---

## Solution overview

```mermaid
flowchart LR
    RAW["Offline extracts<br/>_Data/raw<br/>9 TSV files + manifest"]
    MODEL["Semantic model<br/>19 tables · 113 measures"]
    NB["Python notebooks<br/>14 notebooks · SQLite + DuckDB"]
    CSV["Result exports<br/>5 CSV tables + manifests"]
    VAL["DAX validation<br/>113 measures re-computed"]
    REP["Leadership report<br/>10 pages + drill-through"]
    DOC["Documentation<br/>.docx + .pdf"]
    RAW -->|imported once| MODEL
    RAW -->|read offline| NB
    NB --> CSV -->|folder parameter| MODEL
    MODEL -->|reference values| VAL
    RAW -.->|rebuilt independently| VAL
    MODEL --> REP --> DOC
```

The solution was built in gated phases, and each phase was approved before the next began:

| Phase | Deliverable | Result |
|---|---|---|
| 0 Plan | Living review and implementation plan | Scope, 5 pillars, 30-technique catalogue, 13 hypotheses with decision rules |
| 1 Model | Relationships, date table, helper and event tables, 85 measures | Every measure tested at several grains; one DAX defect found and fixed |
| 2 DAX validation | Python re-implementation of every measure | 113/113 measures, 84,637/84,637 cells match within 1e-9 |
| 3 Notebooks | 14 executed notebooks, 35 figures | 286 query variants timed (1,935 runs) with result-equivalence checks |
| 4 Integration | 5 result tables and 28 measures in Power BI | Every aggregate reconciles to the Python outputs |
| 5 Report | 10 pages plus drill-through, generated as PBIR | 122 visuals; 0 schema errors |
| 6 Documentation | Master documentation (90 pages) | Dictionaries parsed from TMDL, not typed by hand |
| 7 Decision science | Walkthrough for senior management (47 pages) | Each page and visual tied to a decision |

**Pillars**

| Pillar | Code patterns | Leadership question |
|---|---|---|
| P1 Scaling and access paths | 1 to 3 | How does cost grow with data, and what is free to fix? |
| P2 Indexing and sargability | 4 to 8 | Which indexes are worth funding, and when do they stop helping? |
| P3 Query rewrites and correctness | 9 to 12 | Which query forms should be banned or standardised? |
| P4 Window functions and event logic | 13 to 17 | Where does set-based logic replace repeated lookups? |
| P5 Business outcomes | 7, 8, 10, 12 to 17 | What do the tuned queries tell us about the business? |

**Data** (offline extracts; the source database is never queried):

| Table | Rows | Contents |
|---|---:|---|
| Orders | 192,983 | Orders from Oct 2009 to Sep 2016; $13,708,896.30 revenue |
| OrderLines | 286,017 | Order lines; 15.7% have a total price of zero |
| Customers | 189,559 | 156,258 households |
| Products | 4,040 | 9 product groups |
| Campaigns | 239 | 13 channels |
| Subscribers | 5,068,035 | Starts and stops, 3 markets, to Dec 2006 |
| Calendar | 36,890 | 1950 to 2050 with holiday attributes |
| ZipCensus | 32,989 | Census by ZIP code; 309 million people |

---

## The leadership report

Every page follows one standard:
- a red header band with the business question;
- a page navigator;
- a headline sentence computed from the data;
- a row of KPI cards;
- three or four core visuals.

The naive form of a query is shown in grey and the recommended form in teal, so readers never have to read SQL.

| Page | Question it answers |
|---|---|
| Executive | Which SQL practices matter most, and what should we do about them? |
| Scaling | How does query cost grow with data, and do engines agree on the same SQL? |
| Index lab | When does an index pay off, and when does it stop helping? |
| Composite | Which index design fits which query, and do stop rates differ by market? |
| Rewrites | Which query forms should we replace, and which rewrites change the answer? |
| Subscribers | How large is the active subscriber base, and what moves it? |
| Households | How many households are active on a rolling window, and how is that changing? |
| Prices | How often do prices reach new highs, and do national holidays move demand? |
| Data quality | Where is population concentrated, and where is our reference data wrong? |
| Glossary | What do the terms mean, and how were the results produced? |
| Pattern detail | Drill-through: what exactly was tested for a pattern, and did the answer stay the same? |

<table>
<tr>
<td width="50%"><b>Scaling and engines</b><br><img src="_doc/build/img/report/scaling.png" alt="Scaling page"></td>
<td width="50%"><b>Index lab</b><br><img src="_doc/build/img/report/index_lab.png" alt="Index lab page"></td>
</tr>
<tr>
<td><b>Composite indexes and joins</b><br><img src="_doc/build/img/report/composite.png" alt="Composite page"></td>
<td><b>Rewrite lab</b><br><img src="_doc/build/img/report/rewrites.png" alt="Rewrite lab page"></td>
</tr>
<tr>
<td><b>Subscriber base</b><br><img src="_doc/build/img/report/subscribers.png" alt="Subscriber base page"></td>
<td><b>Household activity</b><br><img src="_doc/build/img/report/households.png" alt="Household activity page"></td>
</tr>
<tr>
<td><b>Prices and holidays</b><br><img src="_doc/build/img/report/prices.png" alt="Prices and holidays page"></td>
<td><b>Geography and data quality</b><br><img src="_doc/build/img/report/data_quality.png" alt="Data quality page"></td>
</tr>
<tr>
<td><b>Glossary and method</b><br><img src="_doc/build/img/report/glossary.png" alt="Glossary page"></td>
<td><b>Pattern detail (drill-through, pattern 14)</b><br><img src="_doc/build/img/report/pattern_detail.png" alt="Pattern detail page"></td>
</tr>
</table>

### Semantic model

![Semantic model diagram](_doc/build/img/model_diagram.png)

The model has three kinds of table:
- **Grey:** source tables, imported once.
- **Teal:** tables calculated in the model (event tables, what-if parameters, the 17-row pattern list and `_Measures`).
- **Red:** the Python result tables, loaded from CSV through one folder parameter.

All 113 measures live in `_Measures`, in numbered folders from `00 Base` to `09 Helpers`, and each has a description and a format string.

---

## Python analytics

Each technique notebook follows the same structure: Introduction and hypotheses, Review, Methodology, Analysis, Conclusion, Recommendations. They all use a shared library, `sqlperf`.

| Notebook | Topic | Hypotheses |
|---|---|---|
| 01 | Data preparation: parquet layers, event tables, two embedded databases, reconciliation to Power BI | — |
| 02 | Method cross-checks: timer stability, equivalence check, bootstrap coverage | — |
| 03 | Scaling and access paths (pattern 1) | H1 Supported |
| 04 | Engine differences and CTEs (pattern 2) | H2 Partly supported |
| 05 | Performance improvement 101 (pattern 3) | H3 Partly supported |
| 06 | Index basics, ordering and aggregation (patterns 4, 5) | H4 Supported |
| 07 | Sargability and index thrashing (pattern 6) | H5 Partly supported |
| 08 | Composite indexes on one table and across joins (patterns 7, 8) | H6 Rejected, H12 Supported |
| 09 | Rewriting OR conditions (pattern 9) | H7 Rejected |
| 10 | Anti-joins, join inflation and absence tests (patterns 10 to 12) | H8 Supported, H9 Partly supported |
| 11 | Window shares by state (pattern 13) | — |
| 12 | Active subscribers and households (patterns 14, 15) | H10 Rejected |
| 13 | Record-setting prices and most recent holiday (patterns 16, 17) | H11, H13 Partly supported |
| 14 | Consolidated exports for Power BI | — |

<table>
<tr>
<td width="50%"><img src="_PythonNotebook/images/03_scaling_curves.png" alt="Scaling curves"><br><sub>Runtime by access path as the table grows (log-log)</sub></td>
<td width="50%"><img src="_PythonNotebook/images/06_seek_vs_scan_breakeven.png" alt="Seek vs scan break-even"><br><sub>Index seek vs table scan as selectivity falls</sub></td>
</tr>
<tr>
<td><img src="_PythonNotebook/images/10_join_inflation.png" alt="Join inflation"><br><sub>Join first or aggregate first: orders and ZIP codes per state</sub></td>
<td><img src="_PythonNotebook/images/08_stop_rate_by_market.png" alt="Stop rate by market"><br><sub>Stop rate by market for one start cohort, with 95% intervals</sub></td>
</tr>
</table>

**Benchmark protocol:**
- one warm-up run, then 7 timed runs; the median is reported with a bootstrap 95% interval;
- every pair of forms passes an order-independent result-equivalence check before its timings are compared;
- engines: SQLite 3.49.1 (row store with B-tree indexes) and DuckDB 1.5.3 (columnar);
- environment: Python 3.12; seed 42.

---

## How trust is established

| Control | What is checked |
|---|---|
| Extract integrity | Rows, bytes and SHA-256 of every raw file (`_Data/raw/_manifest.csv`) |
| Model = raw data | Every table rebuilt from raw files matches the model's row counts and totals |
| DAX = Python | Every measure at 32 filter grains, tolerance 1e-9 (`_DaxValidation/results`) |
| Python = Power BI | Aggregates of the five result tables equal the CSV files |
| Query equivalence | Row count and checksum before any speed-up is credited |
| Pre-set decision rules | Every verdict computed in code from a rule written before measurement |

---

## Repository structure

```
├── PBIReport.pbip                 Power BI project (open in Power BI Desktop)
├── PBIReport.SemanticModel/       Semantic model as TMDL
├── PBIReport.Report/              Report as PBIR (11 pages, CorporateRed theme)
├── _Data/                         Extract scripts and manifest (raw TSVs kept local)
├── _DaxValidation/                Python re-implementation and validation of every DAX measure
├── _PythonNotebook/               14 notebooks, sqlperf library, outputs, images, README
├── _staging/                      Report generator (build_report.js) and theme source
├── _doc/                          Plan, master documentation, decision-science report (.docx/.pdf)
│   └── build/                     Document generators, parsed model, diagrams, screenshots
└── Techniques-Reference/          The reference chapter with the 17 code patterns
```

---

## Getting started

**Requirements**
- Power BI Desktop with PBIP/PBIR preview features enabled.
- Python 3.12; install the packages in `_PythonNotebook/requirements.txt`.
- Node.js, for the report and document generators.
- Microsoft Word, to update document fields and export PDFs.

**1. Restore the offline data.** The raw extracts are not in the repository because of their size. Place the TSV files in `_Data/raw`. The manifest in that folder lists the expected rows and SHA-256 for each file.

**2. Run the notebooks**

```bash
cd _PythonNotebook
py -3.12 -m pip install -r requirements.txt
py -3.12 run_notebooks.py --clean     # about 30 minutes; --replay reuses recorded timings
```

**3. Open the report.** Open `PBIReport.pbip` in Power BI Desktop. If the project has moved, set the `Python Outputs Folder` parameter to `_PythonNotebook/outputs/` and refresh only the five result tables.

**4. Validate the DAX** (with the model open in Power BI Desktop)

```bash
cd _DaxValidation
py -3.12 run_notebook.py
```

**5. Regenerate the report pages or documents**

```bash
node _staging/build_report.js
cd _doc/build && npm install
py -3.12 tmdl_parse.py && py -3.12 master_content.py && node build_master.js
powershell -ExecutionPolicy Bypass -File finalise_master.ps1
```

---

## Documentation

| Document | Audience | Contents |
|---|---|---|
| [Solution plan](_doc/SQL_Performance_Tuning_Solution_Plan.docx) | Project sponsors | Living plan: scope, hypotheses, techniques catalogue, as-built records for each phase, delivery log |
| [Master documentation](_doc/SQL_Performance_Tuning_Master_Documentation.pdf) ([.docx](_doc/SQL_Performance_Tuning_Master_Documentation.docx)) | Analysts and engineers | Architecture, report walkthrough, notebook findings, playbook, operations, full measure and column dictionaries |
| [Decision-science report](_doc/SQL_Performance_Tuning_Decision_Science_Report.pdf) ([.docx](_doc/SQL_Performance_Tuning_Decision_Science_Report.docx)) | Senior management | Decisions the solution informs, a page-by-page and visual-by-visual walkthrough, impact and decision matrix |
| [Notebook README](_PythonNotebook/README.md) | Analysts | How the notebooks are organised and run |
| [DAX validation README](_DaxValidation/README.md) | BI developers | Validation method, tolerance and rerun steps |

---

## Limitations

- Timings come from two embedded engines on one machine. Ratios, growth rates, query plans and correctness findings carry over to other platforms; absolute milliseconds do not. Re-run the top patterns on the production platform before quoting timings.
- The stop-rate comparison covers one start cohort (26 Dec 2005) observed for about one year.
- The post-holiday order uplift is not statistically robust (permutation p = 0.13).
- The source tables keep their original SQL Server partition definitions. Refreshing them would contact the database, which this project never does.

## License

See [LICENSE](LICENSE).
