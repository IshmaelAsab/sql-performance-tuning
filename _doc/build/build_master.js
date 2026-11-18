// Master solution documentation generator.
//   py -3.12 -I tmdl_parse.py && py -3.12 -I master_content.py && node build_master.js
//   -> _doc\SQL_Performance_Tuning_Master_Documentation.docx   (then finalise_master.ps1: fields, TOC, PDF)
// Every dictionary and every number below the narrative comes from data\model.json (parsed TMDL) or
// data\content.json (notebook outputs, manifests, validation results). Narrative text is written here.
"use strict";
const fs = require("fs");
const path = require("path");
const { Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle, TableOfContents, PageBreak } = require("docx");

const VERSION = "1.0";
const DATED = "18 November 2026";
const ROOT = path.resolve(__dirname, "..", "..");
const model = JSON.parse(fs.readFileSync(path.join(__dirname, "data", "model.json"), "utf8"));
const C = JSON.parse(fs.readFileSync(path.join(__dirname, "data", "content.json"), "utf8"));
const IMG = path.join(__dirname, "img");
const NBIMG = path.join(ROOT, "_PythonNotebook", "images");

const C_ = require("./docx_common");
const { RED, DARK, MID, LIGHT, TEAL, WHITE, FONT, W, fmtInt, run, rich, P, H1, H2, H3, B, N, gap, caption, T, TC, callout, FIG, MD, makeDoc } = C_;

// ------------------------------------------------------------------ derived facts
const tables = model.tables;
const T_ = (n) => tables.find((t) => t.name === n);
const measures = T_("_Measures").measures;
const nMeasures = measures.length;
const allCols = tables.flatMap((t) => t.columns.map((c) => ({ ...c, table: t.name })));
const calcCols = allCols.filter((c) => c.kind === "calculated");
const rels = model.relationships;
const H = C.hypotheses;
const verdictCount = (v) => H.filter((h) => h.verdict === v).length;
const PS = C.patterns.map((p) => ({ ...p, speedup: Number(p.speedup), ci_low: Number(p.ci_low), ci_high: Number(p.ci_high) }));
const xfmt = (v) => (v >= 100 ? fmtInt(Math.round(v)) : v >= 10 ? v.toFixed(1) : v.toFixed(2)) + "x";
const nLarge = PS.filter((p) => p.gain_class.startsWith("Large")).length;
const nNone = PS.filter((p) => p.gain_class.startsWith("None")).length;
const nCorrect = PS.filter((p) => p.has_correctness_finding === "1").length;
const rawRows = (n) => fmtInt((C.manifest_raw.find((m) => m.table === n) || {}).rows || 0);
const env = C.environment, val = C.validation;
const folders = [...new Set(measures.map((m) => m.displayFolder))].sort();

// ------------------------------------------------------------------ content
const c = [];

// Title page
c.push(new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ children: [new TableCell({
  width: { size: W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: RED },
  borders: { top: { style: BorderStyle.NONE, size: 0, color: RED }, bottom: { style: BorderStyle.NONE, size: 0, color: RED }, left: { style: BorderStyle.NONE, size: 0, color: RED }, right: { style: BorderStyle.NONE, size: 0, color: RED } },
  margins: { top: 1100, bottom: 1100, left: 500, right: 500 },
  children: [
    new Paragraph({ spacing: { after: 200 }, children: [run("MASTER SOLUTION DOCUMENTATION", { color: WHITE, size: 22, bold: true })] }),
    new Paragraph({ spacing: { after: 240 }, children: [run("SQL Performance Tuning", { color: WHITE, size: 64, bold: true })] }),
    new Paragraph({ spacing: { after: 0 }, children: [run("Evidence on which query practices matter, delivered as a validated Power BI model, Python analytics and a leadership report", { color: WHITE, size: 28 })] }),
  ] })] })] }));
c.push(gap(), gap());
c.push(T(["Item", "Detail"], [
  ["Document", "Master solution documentation: specification, findings, playbook, operations and data dictionaries"],
  ["Version", `${VERSION} (final for Phase 6), ${DATED}`],
  ["Audience", "Executives (Sections 1, 4, 5 summary and 6); analysts and engineers (Sections 2, 3, 5, 7 and the appendices)"],
  ["Companion documents", "SQL_Performance_Tuning_Solution_Plan.docx (living plan and delivery log); the decision-science walkthrough (Phase 7)"],
  ["Sources of truth", "Semantic model TMDL (PBIReport.SemanticModel\\definition), report PBIR (PBIReport.Report\\definition), notebook outputs (_PythonNotebook\\outputs), DAX validation results (_DaxValidation\\results)"],
  ["How the dictionaries were made", "Parsed from the saved TMDL files by _doc\\build\\tmdl_parse.py; not typed by hand"],
], [24, 76]));

c.push(new Paragraph({ children: [new PageBreak()] }));
c.push(new Paragraph({ spacing: { after: 200 }, children: [run("Contents", { size: 36, bold: true, color: RED })] }));
c.push(new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }));
c.push(new Paragraph({ children: [new PageBreak()] }));
c.push(new Paragraph({ spacing: { after: 200 }, children: [run("List of Figures", { size: 30, bold: true, color: RED })] }));
c.push(new TableOfContents("List of Figures", { hyperlink: true, captionLabelIncludingNumbers: "Figure" }));
c.push(new Paragraph({ spacing: { before: 400, after: 200 }, children: [run("List of Tables", { size: 30, bold: true, color: RED })] }));
c.push(new TableOfContents("List of Tables", { hyperlink: true, captionLabelIncludingNumbers: "Table" }));

// ---- Executive summary
c.push(H1("Executive Summary"));
c.push(P(`This solution measured 17 SQL code patterns on the organisation's own offline data and turned the evidence into query standards, index priorities and a leadership report. Every number is reproducible: ${fmtInt(C.benchmark.variants)} query variants were timed (${fmtInt(C.benchmark.runs)} individual runs) on two engines, every pair of query forms was checked for identical results before its timings were compared, and all ${nMeasures} DAX measures in the report were re-computed independently in Python.`));
c.push(callout("What leadership needs to know", [
  `**${nLarge} of 17 patterns gave a large speed-up (10x or more)** from a better query form or index: pre-aggregating before a join, indexing the ordering column for "latest / top-N" questions, composite indexes for cohort queries, and keeping event tables for active-base counts.`,
  `**${nNone} patterns gave no gain.** Several widely repeated rules did not hold on this data: rewriting OR conditions, replacing correlated lookups with window functions for "most recent holiday", and CTE versus inline form. Rules of thumb must be measured, not assumed.`,
  `**${nCorrect} patterns carry a correctness finding**: a "faster" or "equivalent" form that returns a different answer. Examples: a join that silently drops 3,424 orders; NOT IN returning no rows at all when the lookup list holds one NULL; join inflation that multiplies counts about 1,157 times. These are reporting risks, not just performance issues.`,
  `**Hypotheses: ${verdictCount("Supported")} supported, ${verdictCount("Partly supported")} partly supported, ${verdictCount("Rejected")} rejected,** each under a decision rule fixed before measurement.`,
], RED));
c.push(gap());
c.push(P("**Decisions this supports:**", { keepNext: true }));
c.push(B("Adopt a query style guide built from the measured patterns (Section 6), with correctness rules ranked above speed rules."));
c.push(B("Fund indexes only where the evidence shows selective, sargable access or ordered retrieval; refuse indexes on low-selectivity filters (break-even at about 18% of rows on this data)."));
c.push(B("Replace calendar-driven daily counts with maintained event tables for the subscriber and household base."));
c.push(B("Add reconciliation controls to every joined KPI, because the largest measured risks are wrong answers, not slow ones."));
c.push(...TC("Solution at a glance", ["Component", "Delivered", "Verified by"], [
  ["Semantic model", `${tables.length} tables, ${allCols.length} columns (${calcCols.length} calculated), ${nMeasures} measures in ${folders.length} folders, ${rels.length} relationships`, "DAX tests at several grains; TMDL on disk"],
  ["DAX validation", `${val.measures_passing} of ${val.measures_in_model} measures pass; ${fmtInt(val.cells_passed)} of ${fmtInt(val.cells)} cells match at ${val.cases} grains`, `Tolerance 1e-9 (largest difference ${val.max_abs_diff.toExponential(0)})`],
  ["Python analytics", `14 notebooks, ${C.manifest_images.length} figures, 13 hypotheses decided`, "Clean top-to-bottom execution; manifests with SHA-256"],
  ["Integration", "5 result tables loaded from CSV through one folder parameter", "Aggregates reconcile to the Python outputs"],
  ["Leadership report", `${C.report_pages.filter((p) => !p.hidden).length} pages plus a drill-through page; ${C.report_pages.reduce((a, p) => a + p.visuals.length, 0)} visuals`, "Schema validation: 0 errors; every page inspected"],
], [18, 52, 30]));

// ---- 1 Executive overview
c.push(H1("1. Executive Overview"));
c.push(H2("1.1 Business problem"));
c.push(P("Query performance is usually managed by folklore: \"avoid OR\", \"indexes are good\", \"CTEs are slow\". The reference material behind this solution takes the opposite position: performance tuning is data analysis, and alternatives should be measured against the business question. Three costs follow from guessing:"));
c.push(B("**Slow analytical queries** delay decisions and raise platform cost. One joined query in this data creates 223,242,930 intermediate rows from 192,983 orders."));
c.push(B("**Wrong-but-fast queries** are worse: inflated counts and NULL-unsafe anti-joins return plausible numbers that nobody questions."));
c.push(B("**No basis for investment.** Without evidence, there is no way to rank index work, rewrites or platform changes."));
c.push(H2("1.2 Objectives"));
[
  "Build a governed semantic model with documented DAX for every pattern's business answer.",
  "Prove every DAX measure in Python from the raw offline files to a tolerance of 1e-9.",
  "Benchmark each naive and recommended query form with a repeatable protocol, after proving both return the same answer.",
  "Estimate how cost scales with data volume and where index use stops paying off.",
  "Return the results to Power BI and present them in a leadership report with a recommendation per pattern.",
  "Document the solution end to end and hand over an operating playbook.",
].forEach((t) => c.push(N(t)));
c.push(H2("1.3 Testable hypotheses and verdicts"));
c.push(P("Each hypothesis had a decision rule written before measurement; verdicts were computed in code. Section 5 and Appendix D give the evidence."));
c.push(...TC("Hypotheses, decision rules and verdicts", ["ID", "Hypothesis", "Decision rule", "Verdict"],
  H.map((h) => [h.id, h.statement, h.decision_rule, `**${h.verdict}**`]), [5, 40, 40, 15], { size: 15 }));
c.push(H2("1.4 Scope and constraints"));
c.push(B("17 code patterns from the reference chapter, grouped into five pillars (Section 2.3)."));
c.push(B("**Offline only.** All analysis uses the extracts in _Data\\raw. The source database was never connected; performance was measured on two embedded engines (SQLite row store, DuckDB columnar) loaded from those files."));
c.push(B("Transferable results are ratios, growth rates, plan shapes and correctness findings. Absolute milliseconds from one laptop are not production timings."));

// ---- 2 Literature & methodology review
c.push(H1("2. Literature and Methodology Review"));
c.push(H2("2.1 Theoretical context"));
c.push(P("The reference chapter (\"Performance Is the Issue: Using SQL Effectively\") argues that most performance problems come from asking the database to do more work than the question requires: reading rows it does not need, multiplying rows through joins, repeating a lookup for every row, or using a predicate the engine cannot answer from an index. It offers 17 code patterns, each paired with a business question, and a naive and an improved way to write it."));
c.push(P("Three ideas from database theory frame the appraisal:"));
c.push(B("**Growth class.** A full scan costs time in proportion to the rows read (O(n)); an index seek costs O(log n); a sort O(n log n). A query's growth class matters more than its runtime today."));
c.push(B("**Access paths and selectivity.** An index pays only when the predicate is selective and sargable (the column is bare and compared with a value of its own type). As selectivity falls, random lookups cost more than a sequential scan."));
c.push(B("**Set-based logic.** Pre-aggregation, window functions and event tables replace repeated per-row work, but only where the engine executes them well; this is an empirical question per engine."));
c.push(H2("2.2 The 17 code patterns"));
c.push(...TC("Code patterns, business questions and measured outcome", ["#", "Pattern", "Pillar", "Headline comparison", "Speed-up [95% CI]", "Gain"],
  PS.map((p) => [p.pattern_no, p.pattern.replace(/^\d+ /, ""), p.pillar.replace(/^P\d /, ""), p.headline_comparison, `${xfmt(p.speedup)} [${xfmt(p.ci_low)}, ${xfmt(p.ci_high)}]`, p.gain_class.split(" (")[0]]),
  [4, 18, 15, 37, 16, 10], { size: 14 }));
c.push(H2("2.3 Pillars"));
c.push(...TC("Analytical pillars", ["Pillar", "Scope", "Patterns", "Leadership question"], [
  ["P1 Scaling and access paths", "Complexity, engine differences, basic hygiene", "1, 2, 3", "How does cost grow as data grows, and what is free to fix?"],
  ["P2 Indexing and sargability", "Single and composite indexes; predicates that use or defeat them", "4 to 8", "Which indexes are worth funding, and when do they stop helping?"],
  ["P3 Query rewrites and correctness", "OR, anti-joins, join inflation, absence tests", "9 to 12", "Which query forms should be banned or standardised?"],
  ["P4 Window functions and event logic", "Shares, running totals, intervals, carry-forward", "13 to 17", "Where does set-based logic replace repeated lookups?"],
  ["P5 Business outcomes", "The answers the queries produce", "7, 8, 10, 12 to 17", "What do the tuned queries tell us about the business?"],
], [24, 32, 12, 32]));
c.push(H2("2.4 Appraisal of the analysis techniques"));
c.push(P("Each technique from the plan's catalogue is listed with how it was applied and how useful it proved. Strength reflects what the technique contributed to a decision, not its sophistication."));
c.push(...TC("Technique appraisal", ["Technique", "Where applied", "What it contributed", "Strength"], [
  ["Benchmark harness: warm-up, 7 timed runs, median", "Notebooks 03 to 13 (all timings)", "Stable medians; run-level timings kept so every figure can be recomputed", "Essential"],
  ["Result-equivalence check (row count + order-independent checksum)", "Every naive / recommended pair", "Exposed 12 variants that return a different answer; 7 patterns with correctness findings", "Essential; highest value"],
  ["Bootstrap 95% interval on speed-up", "Pattern scorecard, all hypotheses", "Separates real gains from noise; gain class uses the interval's lower end", "Essential"],
  ["Log-log scaling regression", "Notebook 03 (H1)", "Scan exponent 0.99, index 0.00: growth class measured, not asserted", "Strong"],
  ["Engine comparison (row store vs columnar)", "Notebooks 04, 09 to 13", "Same SQL differs 7x to 82x between engines; several rewrites help on one engine only", "Strong"],
  ["Selectivity ladder and break-even", "Notebook 06 (H4)", "Index break-even at about 18% of rows", "Strong; directly sets index policy"],
  ["Query-plan capture", "Notebooks 06 to 13", "Confirms why a form is fast (seek vs scan), not just that it is", "Strong"],
  ["Composite-index candidate matrix", "Notebook 08 (H6)", "Rule-of-thumb column order did not predict the fastest design", "Moderate; workload-specific"],
  ["Proportion with confidence interval and Holm-adjusted tests", "Notebook 08 (H12)", "Smallville's stop rate is 13 to 14 points lower than the other markets", "Strong"],
  ["Event study with permutation test", "Notebook 13 (H13)", "Orders up after holidays on average, but not statistically robust (p = 0.13)", "Moderate"],
  ["Concentration (Lorenz curve, top-ZIP share)", "Notebook 11", "Population is highly concentrated in a minority of ZIP codes", "Descriptive"],
  ["DAX re-implementation in Python", "_DaxValidation", "Every report number proven from raw files; one DAX defect found and fixed", "Essential for trust"],
], [26, 22, 38, 14], { size: 15 }));
c.push(H2("2.5 Methodological standards"));
c.push(B(`**Protocol.** ${env.warmup} warm-up run discarded, then ${env.repeats} timed runs; the median is reported. Queries materialise their full result. Seed ${env.seed}. Engines SQLite ${env.sqlite} and DuckDB ${env.duckdb} on Python ${env.python}, ${env.logical_cpus} logical CPUs.`));
c.push(B("**Correctness before speed.** A faster form with a different answer is reported as a correctness finding and never as a speed-up."));
c.push(B("**Effect sizes over p-values.** Performance is judged on ratios against thresholds fixed in advance; statistical tests are used only for the two business hypotheses (H12, H13), with Holm adjustment for multiple comparisons."));
c.push(B("**Heavy naive queries** are run at reduced sizes and extrapolated with the fitted growth curve; extrapolated values are labelled."));
c.push(B("**Independent cross-checks.** Each business answer is computed in SQL, in pandas and in DAX; all three agree."));

// ---- 3 Architecture & data model
c.push(H1("3. Architecture and Data Model"));
c.push(H2("3.1 Solution architecture"));
c.push(P("The offline extracts feed two independent routes: the Power BI model (imported once, never refreshed from the database) and the Python notebooks. The notebooks' results return to the model through CSV files; the DAX validation rebuilds every table from the raw files and checks every measure."));
c.push(...FIG(path.join(IMG, "architecture.png"), "Solution architecture and data lineage"));
c.push(...TC("Project folders", ["Folder", "Contents"], [
  ["_Data\\raw", "Offline extracts of the 9 source tables (TSV) and _manifest.csv with rows, columns, bytes and SHA-256"],
  ["PBIReport.SemanticModel", "Semantic model as TMDL: tables, columns, measures, relationships, Power Query"],
  ["PBIReport.Report", "Report as PBIR: 11 pages, visuals, CorporateRed theme"],
  ["_DaxValidation", "Python re-implementation of every measure, reference queries and results, validation notebook"],
  ["_PythonNotebook", "14 notebooks, shared library sqlperf, parquet layers, images, outputs and manifests"],
  ["_staging", "Report generator build_report.js and the theme source"],
  ["_doc", "Living plan, this master document, the decision-science report; build\\ holds the generators"],
  ["_backup", "Copies of the model and report taken before each phase"],
], [26, 74]));
c.push(H2("3.2 Data model"));
c.push(P(`The model is a star-like design around Orders, OrderLines and Subscribers, with Calendar as the single date table. ${calcCols.length} calculated columns and ${tables.filter((t) => t.source.startsWith("DAX")).length} calculated tables add grains the patterns need; the five Python result tables sit on the right, connected through Pattern.`));
c.push(...FIG(path.join(IMG, "model_diagram.png"), "Semantic model: tables and relationships (from relationships.tmdl)"));
c.push(...TC("Tables in the semantic model", ["Table", "Rows (source)", "Columns", "Source and lineage", "Purpose"],
  tables.map((t) => [t.name, (C.manifest_raw.find((m) => m.table === t.name) || {}).rows ? rawRows(t.name) : "-", String(t.columns.length), t.source,
    t.description || ""]), [16, 11, 8, 30, 35], { size: 14 }));
c.push(H2("3.3 Relationships"));
c.push(...TC("Relationships (parsed from relationships.tmdl)", ["From (many side)", "To (one side)", "Cardinality", "Filter direction", "Active"],
  rels.map((r) => [`${r.fromTable}[${r.fromColumn}]`, `${r.toTable}[${r.toColumn}]`, `${r.fromCardinality}-to-${r.toCardinality}`,
    r.crossFilter === "bothDirections" ? "Both" : "Single", r.active ? "Yes" : "No (USERELATIONSHIP)"]), [30, 26, 16, 12, 16], { size: 15 }));
c.push(P("Inactive relationships are switched on inside the measures that need them (for example ship date, bill date, subscriber stop date and household exit date). The one two-way relationship, Pattern Summary to Pattern, lets the gain-class and correctness slicers filter the benchmark rows."));
c.push(H2("3.4 Power Query lineage"));
c.push(P("No table in this solution was refreshed from the database. The eight imported tables keep their original SQL Server source definitions but were loaded once, before the project, and are documented here for completeness. The five result tables read CSV files through one text parameter, so the solution can be moved by changing a single value."));
const pq = model.expressions[0];
c.push(...TC("Power Query parameter", ["Parameter", "Value", "Description"], [[pq.name, { code: pq.expression.split(" meta ")[0] }, pq.description]], [22, 48, 30]));
c.push(P("Each result table follows the same steps: read the CSV with an explicit UTF-8 encoding, promote headers, select columns, type them with the en-US culture, and build sort-order columns. Analytics Results also adds invisible zero-width characters to item and series labels so that every label has exactly one sort value. Appendix C lists every partition's code."));
c.push(...TC("Calculated (DAX) tables", ["Table", "Purpose"], tables.filter((t) => t.source.startsWith("DAX")).map((t) => [t.name, t.description || ""]), [26, 74]));
c.push(...TC("Calculated columns", ["Table[Column]", "Purpose", "Expression"],
  calcCols.map((cc) => [`${cc.table}[${cc.name}]`, cc.description || "", { code: cc.expression }]), [22, 33, 45], { size: 14 }));
c.push(H2("3.5 Measure layer"));
c.push(P(`All ${nMeasures} measures live in one _Measures table, in numbered display folders. Every measure has a description and a format string; ratios use DIVIDE; time logic is guarded against dates beyond the data. Appendix A lists each measure with its full DAX.`));
c.push(...TC("Measures by display folder", ["Folder", "Measures", "Examples"], folders.map((f) => {
  const ms = measures.filter((m) => m.displayFolder === f);
  return [f, String(ms.length), ms.slice(0, 5).map((m) => m.name).join(", ") + (ms.length > 5 ? ", ..." : "")];
}), [22, 10, 68]));

// ---- 4 Report walkthrough
c.push(H1("4. Report Walkthrough"));
c.push(P("The leadership report follows one page standard (1280 x 720): a red header band with the page title and its business question, a page navigator, a headline sentence computed by a measure, a row of KPI cards, three or four core visuals, and a footer stating the method and the data's as-of dates. The naive form of a query is always dark grey and the recommended form teal, so the reader never has to read SQL."));
const pages = [
  { img: "executive", title: "Executive summary", q: "Which SQL practices matter most, and what should we do about them?",
    read: ["The headline sentence and six cards summarise the scorecard: patterns tested, large gains, no gains, correctness findings and hypothesis verdicts.", "The bar chart ranks the 17 patterns by headline speed-up on a log scale; bars below 1x mean the recommended form was slower.", "The two tables list the hypothesis register and the patterns whose faster form changes the answer. Right-click a pattern and choose Drill through to see every variant tested."],
    insight: `Gains are extremely uneven: the top three patterns run 1,700x to 12,800x faster, while six of 17 show no gain. Seven patterns carry a correctness finding.`,
    board: "Invest in the few practices that deliver orders-of-magnitude gains (pre-aggregation, ordered indexes, event tables) and treat the correctness findings as the first items in the query style guide." },
  { img: "scaling", title: "Scaling and engines", q: "How does query cost grow with data, and do engines agree on the same SQL?",
    read: ["The log-log chart shows median runtime by access path as the table grows from 10,000 to 3 million rows; a slope of 1 means linear growth.", "The exponent table gives the fitted slopes; the engine chart compares the same four queries on a row store and a columnar engine."],
    insight: "A full scan for MAX grows linearly (exponent 0.99); the index lookup is flat (0.00) and 1,725 times faster at 3 million rows. The same SQL ran 7x to 82x faster on the columnar engine.",
    board: "Describe heavy queries by growth class when planning capacity, and re-benchmark query standards whenever the platform changes: engine choice moves cost more than most rewrites." },
  { img: "index_lab", title: "Index lab", q: "When does an index pay off, and when does it stop helping?",
    read: ["The price-threshold slicer drives the cards: how many order lines match a price and what share of the table that is.", "The left chart compares seek and scan as the share of matching rows rises; the top-right chart shows top-N retrieval; the bottom-right chart shows the speed-up from keeping the column bare in the predicate."],
    insight: "Below 1% selectivity the index is 10x to 174x faster; the advantage disappears at about 18% of rows. Wrapping the column in a function costs up to 245x.",
    board: "Fund indexes for selective filters and ordered retrieval only, and make 'no functions on indexed columns' a code-review rule." },
  { img: "composite", title: "Composite indexes and joins", q: "Which index design fits which query, and do stop rates differ by market?",
    read: ["The matrix shows median milliseconds for seven queries under four index designs; lower is better.", "The cards and bar chart give the stop rate, with its 95% interval, for subscribers who started on 26 Dec 2005; the line chart compares calendar and book prices."],
    insight: "The equality-first composite index won most queries, but no single rule predicted the best design. Smallville's stop rate (20.9%) is about 13 to 14 points below Gotham and Metropolis.",
    board: "Choose composite indexes from the actual workload, tested, not from rules of thumb; investigate what Smallville does differently before applying it elsewhere." },
  { img: "rewrites", title: "Rewrite lab", q: "Which query forms should we replace, and which rewrites change the answer?",
    read: ["The left chart compares naive, recommended and alternative forms for patterns 9 to 12.", "The top-right chart shows true orders against rows after joining to ZIP codes for the four largest states; the bottom-right chart counts states with no order for each top-10 product."],
    insight: "Joining before aggregating inflates 192,983 orders into 223 million rows (1,157 times); pre-aggregation removes the problem. OR rewrites gave no gain with indexes in place.",
    board: "Mandate pre-aggregation to the join grain and a reconciliation check on every joined KPI; do not spend effort rewriting OR conditions by habit." },
  { img: "subscribers", title: "Subscriber base", q: "How large is the active subscriber base, and what moves it?",
    read: ["Cards give the active base at the end of the data and the starts and stops within it; the market slicer filters the whole page.", "The line shows the active base on the first day of each month; the column chart splits starts and stops by year."],
    insight: "2,390,793 subscribers were active at the end of the data. Stops overtook starts in 2006, so the base peaked early in 2006 and declined for the rest of the year.",
    board: "Track net change monthly; when stops lead starts, retention becomes the growth lever." },
  { img: "households", title: "Household activity", q: "How many households are active on a rolling window, and how is that changing?",
    read: ["The window slicer sets the activity window (default 365 days); cards show active households, ordering households, entries and exits.", "The line shows households with an order in the window ending on the first day of each month; the bars show entries, exits and orders by year."],
    insight: "25,461 of 156,258 known households ordered in the last 365 days of the data. The active base peaked around 2015 at about 40,000 and has since fallen.",
    board: "Use rolling activity, not order volume, as the customer-base health measure, and target the households that exited after 2015." },
  { img: "prices", title: "Prices and holidays", q: "How often do prices reach new highs, and do national holidays move demand?",
    read: ["The left chart is an event study: orders on each day after a national holiday relative to the same-year weekday average (1 = average).", "The right charts show how many record-price days products have and which holidays preceded the most 2015 orders."],
    insight: "1,983 price increases set a new high across 4,040 products. Orders run above average in the two weeks after a holiday, but the effect is not statistically robust (p = 0.13).",
    board: "Do not plan holiday campaigns on this effect alone; monitor record-price days as a price-change control." },
  { img: "data_quality", title: "Geography and data quality", q: "Where is population concentrated, and where is our reference data wrong?",
    read: ["Cards count orders with unrecognised state codes, ZIP codes missing from the census and no customer record.", "The bar chart ranks states by the share of population in their largest ZIP code; the table lists the unrecognised state codes; the curve shows cumulative population by share of ZIP codes."],
    insight: "3,154 orders carry 41 unrecognised state codes (including Canadian provinces and a blank); 6,513 have a ZIP code not in the census and 3,424 have no customer record.",
    board: "Fix reference data at the source and report exceptions; every geography-based KPI is affected by these orders." },
  { img: "glossary", title: "Glossary and method", q: "What do the terms mean, and how were the results produced?",
    read: ["Terms on the left, method on the right and the decision rule and verdict for every hypothesis below."],
    insight: "The page makes the report self-explaining: every verdict can be traced to a rule fixed in advance.",
    board: "Use this page when challenging a number; it states what each term means and what the timings do and do not prove." },
  { img: "pattern_detail", title: "Pattern detail (drill-through)", q: "What exactly was tested for this pattern, and what does it show?",
    read: ["Reached by right-clicking a pattern on the Executive page. The cards give the headline speed-up and its interval; the left table lists every variant timed, with engine, table size, median, result match and plan type; the right table gives the comparison, verdicts and recommendation. Shown here for pattern 14, active subscribers by day."],
    insight: "For pattern 14 a maintained event table answers the 7-day question 12,759 times faster than the calendar method, while the event query as printed in the reference returns a different answer.",
    board: "Use the drill-through to settle technical disputes: it shows whether a speed-up came with the same answer." },
];
pages.forEach((pg) => {
  c.push(H2(`4.${pages.indexOf(pg) + 1} ${pg.title}`));
  c.push(P(`**Business question.** ${pg.q}`));
  c.push(...FIG(path.join(IMG, "report", pg.img + ".png"), `Report page: ${pg.title}`));
  c.push(P("**How to read it.**", { keepNext: true }));
  pg.read.forEach((t) => c.push(B(t)));
  c.push(P(`**Insight.** ${pg.insight}`));
  c.push(callout("Board interpretation", pg.board));
  c.push(gap());
});

// ---- 5 Python analytics & hypotheses
c.push(H1("5. Python Analytics and Hypotheses"));
c.push(P(`Fourteen notebooks in _PythonNotebook run top to bottom in fresh processes with no errors and no warnings. Notebook 01 prepares the data layers, 02 checks the methods, 03 to 13 each cover one or two code patterns, and 14 assembles the exports for Power BI. Each technique notebook follows the same structure: introduction and hypotheses, review, methodology, analysis, conclusion and recommendations.`));
c.push(H2("5.1 Hypothesis register"));
c.push(...TC("Hypothesis register: measured statistic and verdict", ["ID", "Pillar", "Measured", "Verdict"],
  H.map((h) => [h.id, h.pillar.replace(/^P\d /, ""), h.statistic, `**${h.verdict}**`]), [5, 17, 62, 16], { size: 15 }));
c.push(H2("5.2 Pattern scorecard"));
c.push(...FIG(path.join(NBIMG, "14_pattern_scorecard.png"), "Pattern scorecard: headline speed-up with 95% interval (notebook 14)"));
c.push(...TC("Correctness findings", ["Pattern", "Finding"], PS.filter((p) => p.has_correctness_finding === "1").map((p) => [p.pattern, p.correctness_finding]), [30, 70]));
const CAP = {
  "02_timer_stability": "The same query timed 60 times: single runs vary, the median is steady",
  "03_complexity_simulation": "Cost growth relative to 10,000 rows for constant, logarithmic, linear and n log n work (theory)",
  "03_scaling_curves": "Measured median runtime by access path as the table grows (log-log)",
  "04_cte_vs_inline": "Recency filter written as a CTE and inline, on both engines",
  "04_engine_comparison": "The same aggregation queries on a row store and a columnar engine",
  "05_perf101_duckdb": "DuckDB: naive and lean form of five everyday habits",
  "05_perf101_sqlite": "SQLite: naive and lean form of five everyday habits",
  "06_price_selectivity": "How many order lines each price matches (selectivity profile)",
  "06_seek_vs_scan_breakeven": "Index seek against table scan as the share of matching rows rises",
  "06_topn_cost": "Top-N by price: walking the index against scanning and sorting",
  "07_index_write_cost": "Loading 286,017 rows: every index is paid for on each write",
  "07_sargable_pairs": "Wrapped against bare column in the predicate (SQLite, indexes present)",
  "08_avg_price_by_month": "Average monthly unit price of calendars and books under $100",
  "08_index_design_matrix": "Median runtime of seven queries under four index designs (dark = fast)",
  "08_join_three_tables": "Monthly average price across three tables, by index design",
  "08_join_two_tables": "Orders from Massachusetts joined to their customers, by index design",
  "08_stop_rate_by_market": "Stop rate by market for the 26 Dec 2005 start cohort with 95% intervals",
  "08_stop_rate_index_designs": "Stop rate for one start date out of 5 million subscribers, by index design",
  "09_or_rewrites_duckdb": "DuckDB: OR forms and their rewrites (no indexes)",
  "09_or_rewrites_sqlite": "SQLite: OR forms and their rewrites (indexes on every filtered column)",
  "10_join_inflation": "Orders and ZIP codes per state: join first or aggregate first",
  "11_lorenz_population": "Cumulative population share by share of ZIP codes (Lorenz curve)",
  "11_top_zip_share_by_state": "Share of each state's population in its largest ZIP code",
  "11_window_vs_join": "Share of group total: join form and window form",
  "12_active_households": "Households with an order in the previous 365 days",
  "12_active_subscribers": "Active subscriber base at month end",
  "12_active_subscribers_scaling": "Calendar method cost grows with each reporting day; event method barely does",
  "12_calendar_vs_event_households": "Active households, 7 days: calendar against event methods",
  "12_calendar_vs_event_subscribers": "Active subscribers, 7 days: calendar against event methods",
  "12_starts_vs_stops": "Monthly starts and stops: the base shrinks when stops lead",
  "13_holiday_correlated_vs_window": "Most recent holiday for 2015 orders: three methods",
  "13_holiday_event_study": "Orders by days since a national holiday against the same-year weekday average",
  "13_record_days_correlated_vs_window": "Record price days: correlated subquery against window function",
  "13_record_price_distribution": "Products by number of record-price days",
  "14_pattern_scorecard": "Pattern scorecard",
};
let sec = 3;
C.notebooks.filter((n) => n.no >= 1 && n.no <= 13).forEach((n) => {
  c.push(H2(`5.${sec++} ${n.title}`));
  if (n.question) c.push(P(`**Business question.** ${n.question}`));
  const hs = H.filter((h) => Number(h.notebook) === n.no);
  if (hs.length) c.push(...TC(`Hypotheses tested in notebook ${String(n.no).padStart(2, "0")}`, ["ID", "Measured", "Verdict"],
    hs.map((h) => [h.id, h.statistic, `**${h.verdict}**`]), [6, 76, 18], { size: 15 }));
  n.figures.forEach((f) => c.push(...FIG(path.join(NBIMG, f + ".png"), CAP[f] || f, 560, 520)));
  c.push(H3("What the analysis shows"));
  c.push(...MD(n.conclusion.replace(/^\*\*Reading the result\.\*\*\s*/m, "")));
  if (n.recommendations) { c.push(H3("Recommendations")); c.push(...MD(n.recommendations)); }
  if (n.caveats) c.push(callout("Data caveats", n.caveats, MID));
  c.push(gap());
});
c.push(H2(`5.${sec++} Notebook 14: consolidated exports`));
c.push(P(`Notebook 14 gathers the results into five files for Power BI and checks them structurally: every hypothesis has exactly one verdict, every pattern has a headline speed-up with an interval, and every label in a result set has exactly one sort order. Appendix E lists every exported column.`));
c.push(H2(`5.${sec++} Overall data caveats`));
c.push(B("Timings come from one laptop and two embedded engines. Ratios, growth rates and plan shapes transfer; absolute milliseconds do not."));
c.push(B("Large tables for the scaling tests are replications of the real order lines, so value distributions are constant by construction."));
c.push(B("Some naive queries were run at reduced size and extrapolated (pattern 11 on SQLite); these values are labelled."));
c.push(B("The stop-rate comparison is one start cohort (26 Dec 2005, 4,056 starts) observed for about one year."));

// ---- 6 Strategic recommendations & playbook
c.push(H1("6. Strategic Recommendations and Playbook"));
c.push(H2("6.1 Recommendations by pattern"));
c.push(P("Each recommendation is tied to its measured evidence and the report page where it can be checked. Owners are roles, to be named by the organisation."));
const owner = (no) => ([1, 4, 5, 6, 7, 8].includes(no) ? "Data platform (indexes)" : [14, 15, 16].includes(no) ? "Data engineering (pipelines)" : [10, 11, 12, 3].includes(no) ? "BI and analytics (query standards)" : "Query standards group");
const pageOf = (no) => ({ 1: "Scaling", 2: "Scaling", 3: "Executive", 4: "Index lab", 5: "Index lab", 6: "Index lab", 7: "Composite", 8: "Composite", 9: "Rewrites", 10: "Rewrites", 11: "Rewrites", 12: "Rewrites", 13: "Data quality", 14: "Subscribers", 15: "Households", 16: "Prices", 17: "Prices" }[no]);
c.push(...TC("Recommendations with evidence, owner and report page", ["Pattern", "Evidence", "Recommendation", "Owner", "Page"],
  PS.map((p) => [p.pattern, `${xfmt(p.speedup)} (${p.gain_class.split(" (")[0].toLowerCase()} gain)${p.has_correctness_finding === "1" ? "; correctness finding" : ""}`, p.recommendation, owner(Number(p.pattern_no)), pageOf(Number(p.pattern_no))]),
  [19, 17, 40, 14, 10], { size: 14 }));
c.push(H2("6.2 Query style guide: rules in priority order"));
c.push(P("Correctness rules come first because the largest measured risks were wrong answers, not slow ones."));
[
  "**Reconcile every joined count to its base table.** Aggregate to the join grain before joining; never COUNT after a many-to-many join (pattern 11: 1,157x inflation).",
  "**Use NOT EXISTS, never NOT IN, against a column that can hold NULL** (pattern 10: one NULL makes NOT IN return nothing).",
  "**Test what a 'redundant' join removes.** A join to a dimension silently drops rows without a match (pattern 3: 3,424 orders).",
  "**State the grain of absence and 'record' questions explicitly**, and test the query against that definition (patterns 12, 16).",
  "**Keep indexed columns bare in predicates**; store data in the type it is compared in (pattern 6: up to 245x).",
  "**Index ordering columns for latest, top-N, MIN and MAX questions** (patterns 1 and 5: 250x to 1,700x).",
  "**Keep event tables for active-base reporting** instead of counting from the calendar each day (patterns 14 and 15).",
  "**Do not rewrite by habit.** OR conditions, CTEs and window carry-forward showed no gain here; rewrite only when a plan shows a scan or nested loop, and prove equivalence first.",
].forEach((t) => c.push(N(t, "numbers2")));
c.push(H2("6.3 Action plan by horizon"));
c.push(...TC("Action plan", ["Horizon", "Action", "Owner", "Success measure"], [
  ["Now (0 to 30 days)", "Publish the style guide (Section 6.2) and add the three correctness rules to code review", "Query standards group", "Rules adopted; reviews cite them"],
  ["Now (0 to 30 days)", "Add reconciliation checks to every KPI built on a join (row counts and totals against base tables)", "BI and analytics", "Checks run on each refresh; exceptions reported"],
  ["Now (0 to 30 days)", "Correct reference data: 41 unrecognised state codes, 6,513 orders with unknown ZIP codes, 3,424 orders without a customer", "Data owners", "Exception counts on the Data quality page fall"],
  ["Next (1 to 3 months)", "Build and maintain daily event tables for subscribers and households; point base KPIs at them", "Data engineering", "Base KPIs equal the calendar method; runtime falls"],
  ["Next (1 to 3 months)", "Review index candidates against the break-even rule (selective, sargable, ordered access); drop indexes on low-selectivity columns", "Data platform", "Index portfolio documented with evidence; load times measured"],
  ["Next (1 to 3 months)", "Repeat the benchmark on the production platform for the top 8 patterns", "Data platform", "Ratios confirmed or revised on the production engine"],
  ["Later (3 to 6 months)", "Investigate Smallville's lower stop rate (plan mix, channel, tenure) on further cohorts", "Commercial analytics", "Retention drivers identified and tested"],
  ["Later (3 to 6 months)", "Extend the method to the organisation's own slowest reports, using the same harness and equivalence checks", "BI and analytics", "Top 10 slow reports measured and fixed"],
], [16, 46, 18, 20]));

// ---- 7 Operations & maintenance
c.push(H1("7. Operations and Maintenance"));
c.push(H2("7.1 Refresh cadence"));
c.push(...TC("Refresh cadence by component", ["Component", "Trigger", "How", "Notes"], [
  ["Offline extracts (_Data\\raw)", "When new source data is approved", "run_extract.cmd (extract script); regenerate _manifest.csv", "Never refresh model tables from the database inside this solution; reload only after an approved re-extract"],
  ["Python notebooks", "After a re-extract or a method change", "py -3.12 run_notebooks.py --clean", "Writes new timings; use --replay to re-execute with the recorded timings so prose and numbers stay identical"],
  ["Power BI result tables", "After notebooks 14 outputs change", "Refresh only the five result tables in Power BI Desktop", "They read outputs\\*.csv through the Python Outputs Folder parameter"],
  ["DAX validation", "After any measure or model change", "cases.py, export_reference.ps1, build_notebook.py, run_notebook.py", "Fails if any measure has no Python implementation"],
  ["Report", "After any page change", "node _staging/build_report.js, then validate", "Pages are generated; do not edit page JSON by hand"],
  ["Documentation", "End of each change", "tmdl_parse.py, master_content.py, build_master.js, finalise_master.ps1", "Dictionaries are regenerated from TMDL"],
], [20, 20, 30, 30], { size: 15 }));
c.push(H2("7.2 Notebook execution protocol"));
[
  "Use Python 3.12 (the installation with the pinned packages in requirements.txt).",
  "Run from outside the notebook folder with isolated mode where possible; never place helper scripts named after standard modules next to the notebooks.",
  "Run all notebooks in fresh processes: py -3.12 run_notebooks.py --clean (about 30 minutes; each cell has a 30-minute timeout).",
  "Check: zero errors, zero warnings; outputs\\_manifest.csv and images\\_manifest.csv regenerated; hypothesis verdicts unchanged or explained.",
  "If the prose must match a recorded run exactly, re-execute with --replay so the timings are read from outputs\\timings_NN.json.",
].forEach((t) => c.push(N(t, "numbers3")));
c.push(H2("7.3 Change management for the model (TMDL) and report (PBIR)"));
c.push(B("**Back up first.** Copy the SemanticModel and Report definition folders to _backup\\<phase>_before_<yyyymmdd> before any change."));
c.push(B("**Model changes** are made through the live modelling connection with Power BI Desktop open, then saved (Ctrl+S); the TMDL on disk is the record. Calculated-column refreshes run one table at a time."));
c.push(B("**Measure rules**: measures only in _Measures; numbered display folders; a description and format string on every measure; DIVIDE for ratios; sort-order columns in Power Query, not DAX."));
c.push(B("**Every measure change** is followed by the DAX validation run; a measure without a Python twin fails the run."));
c.push(B("**Report changes** are made in _staging\\build_report.js, regenerated, validated (0 errors, 0 warnings) and reloaded in Desktop only when it has no unsaved changes; each page is then captured and inspected."));
c.push(B("**Version control**: commit model, report, notebooks and documentation together; keep the large raw extracts out of the repository."));
c.push(H2("7.4 Reconciliation controls"));
c.push(...TC("Reconciliation controls", ["Control", "Check", "Where"], [
  ["Extract integrity", "Rows, columns, bytes and SHA-256 of every raw file", "_Data\\raw\\_manifest.csv"],
  ["Model = raw data", "Row counts and totals of every table rebuilt from raw files equal the model", "_DaxValidation notebook"],
  ["DAX = Python", `Every measure at ${val.cases} grains, tolerance 1e-9`, "_DaxValidation\\results\\scorecard_by_measure.csv"],
  ["Python = Power BI", "Aggregates of the five result tables equal the CSV files", "Phase 4 reconciliation queries"],
  ["Query equivalence", "Row count and order-independent checksum before timings are compared", "benchmark_results.csv, result_match column"],
  ["Outputs integrity", "Rows and SHA-256 of every export and image", "outputs\\_manifest.csv, images\\_manifest.csv"],
], [22, 48, 30]));
c.push(H2("7.5 Known limitations"));
c.push(B("Timings are from embedded engines on one machine; repeat the top patterns on the production platform before quoting milliseconds."));
c.push(B("The imported source tables still carry their original SQL Server partition definitions; refreshing them would contact the database, which this solution never does."));
c.push(B("The Pattern detail page shows blanks when opened directly; it is meant to be reached by drill-through. Its headline sentence is truncated for patterns with a long correctness finding; the full text is in the right-hand table."));
c.push(B("The Python Outputs Folder parameter holds an absolute path; change it when the project moves."));

// ---- Appendices
c.push(H1("Appendix A. Measure Dictionary"));
c.push(P(`All ${nMeasures} measures, parsed from _Measures.tmdl, grouped by display folder. Each entry gives the format string, the description and the full DAX expression.`));
folders.forEach((f) => {
  c.push(H2(`A.${folders.indexOf(f) + 1} ${f}`));
  const ms = measures.filter((m) => m.displayFolder === f);
  c.push(...TC(`Measures in folder ${f}`, ["Measure", "Description and DAX"], ms.map((m) => [
    `**${m.name}**\nFormat: ${m.formatString || "(text)"}`, [m.description, { code: m.expression }]]), [26, 74], { size: 14, split: true }));
});
c.push(H1("Appendix B. Column Dictionary"));
c.push(P(`All ${allCols.length} columns in ${tables.length} tables, parsed from the table TMDL files. Kind is data (loaded from the source) or calculated (DAX). Hidden columns are technical keys or sort helpers.`));
tables.filter((t) => t.columns.length && t.name !== "_Measures").forEach((t, i) => {
  c.push(H2(`B.${i + 1} ${t.name}`));
  if (t.description) c.push(P(t.description));
  c.push(...TC(`Columns of ${t.name}`, ["Column", "Type", "Kind", "Source / expression", "Properties", "Description"], t.columns.map((cc) => [
    cc.name, cc.dataType, cc.kind, cc.kind === "calculated" ? { code: cc.expression } : cc.sourceColumn,
    [cc.hidden ? "hidden" : "", cc.sortByColumn ? `sort by ${cc.sortByColumn}` : "", cc.formatString ? `format ${cc.formatString}` : "", cc.summarizeBy && cc.summarizeBy !== "none" ? `summarise ${cc.summarizeBy}` : ""].filter(Boolean).join("; "),
    cc.description || ""]), [18, 9, 9, 24, 18, 22], { size: 13, split: true }));
});
c.push(H1("Appendix C. Partitions and Power Query Code"));
c.push(P("Source code of every table partition, parsed from TMDL. Imported tables show the original database query, kept for completeness and never run in this solution."));
tables.filter((t) => t.partitions.length).forEach((t) => {
  c.push(H3(`${t.name} (${t.partitions[0].type || "m"}, ${t.partitions[0].mode || "import"})`));
  c.push(T(["Source"], [[{ code: t.partitions[0].source || "(none)" }]], [1], { size: 15, split: true, headFill: DARK }));
  c.push(gap());
});
c.push(H1("Appendix D. Hypothesis Register"));
c.push(...TC("Full hypothesis register (hypothesis_results.csv)", ["ID", "Statement and rule", "Statistic and evidence", "Verdict", "Nb"],
  H.map((h) => [h.id, `${h.statement}\n*Rule:* ${h.decision_rule}`, `${h.statistic}\n${h.evidence}`, h.verdict, h.notebook]), [5, 38, 41, 11, 5], { size: 14, split: true }));
c.push(H1("Appendix E. Python Output Dictionary"));
c.push(P("Columns of every file exported by the notebooks (output_dictionary.csv)."));
const files = [...new Set(C.output_dictionary.map((r) => r.file))];
files.forEach((f) => {
  const rows = C.output_dictionary.filter((r) => r.file === f);
  c.push(H3(f));
  c.push(P(rows[0].file_description));
  c.push(T(["Column", "Type", "Non-null", "Example"], rows.map((r) => [r.column, r.dtype, fmtInt(r.non_null), String(r.example).slice(0, 80)]), [30, 14, 14, 42], { size: 14 }));
  c.push(gap());
});
c.push(H2("Python data layers"));
c.push(P("Columns of the cleaned data layers built by notebook 01 (data_dictionary.csv)."));
[...new Set(C.data_dictionary.map((r) => r.table))].forEach((t) => {
  const rows = C.data_dictionary.filter((r) => r.table === t);
  c.push(H3(`${t}: ${rows[0].table_description}`));
  c.push(T(["Column", "Type", "Rows", "Non-null", "Distinct"], rows.map((r) => [r.column, r.type, fmtInt(r.rows), fmtInt(r.non_null), fmtInt(r.distinct)]), [32, 18, 16, 16, 18], { size: 14 }));
  c.push(gap());
});
c.push(H1("Appendix F. File Manifests"));
c.push(...TC("Offline extracts (_Data\\raw\\_manifest.csv)", ["File", "Rows", "Columns", "Bytes", "SHA-256"],
  C.manifest_raw.map((m) => [m.file, fmtInt(m.rows), m.columns, fmtInt(m.bytes), { code: m.sha256 }]), [16, 12, 9, 14, 49], { size: 14 }));
c.push(...TC("Notebook outputs (_PythonNotebook\\outputs\\_manifest.csv)", ["File", "Rows", "Bytes", "SHA-256"],
  C.manifest_outputs.map((m) => [m.file, fmtInt(m.rows), fmtInt(m.bytes), { code: m.sha256 }]), [26, 11, 13, 50], { size: 13, split: true }));
// no trailing gap: the table ends a page and a gap paragraph would push a blank page before Appendix G
c.push(caption("Table", "Notebook figures (_PythonNotebook\\images\\_manifest.csv)"), T(["File", "Bytes", "SHA-256"],
  C.manifest_images.map((m) => [m.file, fmtInt(m.bytes), { code: m.sha256 }]), [34, 12, 54], { size: 13, split: true }));
c.push(H1("Appendix G. Glossary"));
c.push(...TC("Glossary", ["Term", "Meaning"], [
  ["Naive form", "The query as first written in the reference material, before any rewrite or index."],
  ["Recommended form", "The rewrite or index design the reference proposes; it must return the same rows to count."],
  ["Speed-up", "Median runtime of the naive form divided by that of the recommended form; below 1 means the recommendation was slower."],
  ["Gain class", "Large (10x or more), material (2x to 10x), small (1.2x to 2x) or none, judged on the lower end of the 95% interval."],
  ["Correctness finding", "A supposedly equivalent rewrite that returns a different answer on this data."],
  ["Selectivity", "The share of rows a filter keeps; indexes help when it is small."],
  ["Sargable", "A predicate the engine can answer from an index: the column stands alone, compared with a constant of its own type."],
  ["Scaling exponent", "Slope of log runtime on log rows: about 1 grows linearly with data, about 0 stays constant."],
  ["Event method", "Counting active members from start (+1) and stop (-1) events with a running total, instead of re-counting every day."],
  ["Join inflation", "Row multiplication when a join matches many rows on both sides; counts after the join are overstated."],
  ["Anti-join", "A query that keeps rows with no match in another table (NOT EXISTS, NOT IN, LEFT JOIN ... IS NULL)."],
  ["Row store / columnar", "Engines that store data by row (good for point lookups with indexes) or by column (good for scans and aggregation)."],
  ["Bootstrap interval", "A confidence interval made by resampling the timed runs; used for every speed-up."],
  ["Holm adjustment", "A correction that keeps the chance of any false positive below 5% when several comparisons are tested."],
  ["TMDL / PBIR", "Text formats of the Power BI semantic model and report, kept in version control."],
  ["BLANK", "Power BI's empty value; it propagates through arithmetic and is treated as earlier than any date."],
], [22, 78]));
c.push(H1("Appendix H. Decisions, Validation Log and Delivery"));
c.push(...TC("Remediation log from the DAX validation (remediation_log.csv)", ["ID", "Measures", "Classification", "Finding and action", "Status"],
  C.remediation.map((r) => [r.id, r.measures, r.classification, `${r.finding} ${r.action}`, r.status]), [6, 20, 14, 42, 18], { size: 14 }));
c.push(...TC("Delivery by phase", ["Phase", "Date", "Outcome"], [
  ["0 Plan", "16 Nov 2026", "Plan approved with all recommended defaults (Q1 to Q11)"],
  ["1 Model foundations", "16 Nov 2026", "Relationships, calculated columns, helper tables and 85 measures; ZipCensus reduced from 666 to 13 columns; Auto date/time off"],
  ["2 DAX validation", "17 Nov 2026", "85 of 85 measures pass; 55,845 cells match"],
  ["3 Python notebooks", "17 Nov 2026", "14 notebooks; 286 variants timed; 13 hypotheses decided"],
  ["4 Integration", "17 Nov 2026", `5 result tables and 28 measures added; ${val.measures_passing} of ${val.measures_in_model} measures pass (${fmtInt(val.cells)} cells)`],
  ["5 Leadership report", "18 Nov 2026", "10 pages plus drill-through, 122 visuals; 0 validation errors; three screenshot review rounds"],
  ["6 Documentation", "18 Nov 2026", "This master document (.docx and .pdf) with dictionaries parsed from TMDL"],
], [20, 14, 66]));

const doc = makeDoc({ title: "SQL Performance Tuning: Master Solution Documentation", header: "SQL Performance Tuning  |  Master Solution Documentation", version: VERSION, dated: DATED, children: c });
const out = path.join(__dirname, "..", "SQL_Performance_Tuning_Master_Documentation.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("written", out, buf.length); });
