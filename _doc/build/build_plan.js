// Living plan generator: node build_plan.js  ->  _doc\SQL_Performance_Tuning_Solution_Plan.docx
// Edit the content blocks below at the end of each phase (delivery log, decisions, verified findings) and re-run.
const fs = require("fs");
const path = require("path");
const d = require("docx");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, AlignmentType,
  HeadingLevel, LevelFormat, BorderStyle, Footer, Header, PageNumber, TableOfContents, PageBreak, VerticalAlign } = d;

const VERSION = "0.9";
const STATUS = "Phases 1 to 7 complete; solution delivered, awaiting final sign-off";
const DATED = "18 November 2026";

const RED = "E60000", DARK = "4A4D4E", MID = "7F8182", LIGHT = "F4F4F4", TEAL = "007C92", WHITE = "FFFFFF", LINE = "D0D0D0";
const FONT = "Arial";
const W = 9600; // content width (A4, 0.8" margins)

// ---------- helpers ----------
const run = (t, o = {}) => new TextRun({ text: t, font: FONT, size: o.size || 20, bold: o.bold, italics: o.italics, color: o.color || "222222" });
function rich(text, o = {}) { // **bold** segments
  return String(text).split(/(\*\*[^*]+\*\*)/).filter(Boolean).map(s =>
    s.startsWith("**") ? run(s.slice(2, -2), { ...o, bold: true }) : run(s, o));
}
const P = (text, o = {}) => new Paragraph({ children: rich(text, o), spacing: { before: o.before ?? 60, after: o.after ?? 120, line: 276 }, alignment: o.align, keepNext: o.keepNext });
const H1 = t => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })], pageBreakBefore: true });
const H2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = t => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (text, level = 0) => new Paragraph({ numbering: { reference: "bullets", level }, children: rich(text), spacing: { before: 20, after: 60, line: 264 } });
const N = text => new Paragraph({ numbering: { reference: "numbers", level: 0 }, children: rich(text), spacing: { before: 20, after: 60, line: 264 } });
const cellBorder = { style: BorderStyle.SINGLE, size: 4, color: LINE };
const borders = { top: cellBorder, bottom: cellBorder, left: cellBorder, right: cellBorder };

function T(headers, rows, widths, o = {}) {
  const sum = widths.reduce((a, b) => a + b, 0);
  const cw = widths.map(w => Math.round(w * W / sum));
  cw[cw.length - 1] += W - cw.reduce((a, b) => a + b, 0);
  const size = o.size || 16;
  const mk = (txt, i, head, zebra) => new TableCell({
    width: { size: cw[i], type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.TOP,
    shading: { type: ShadingType.CLEAR, color: "auto", fill: head ? RED : (zebra ? LIGHT : WHITE) },
    margins: { top: 50, bottom: 50, left: 80, right: 80 },
    children: String(txt).split("\n").map(line => new Paragraph({ spacing: { before: 0, after: 0, line: 240 },
      children: head ? [run(line, { size, bold: true, color: WHITE })] : rich(line, { size }) }))
  });
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: cw,
    rows: [new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, i) => mk(h, i, true)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => mk(c, i, false, ri % 2 === 1)) }))]
  });
}
const gap = () => new Paragraph({ spacing: { before: 0, after: 120 }, children: [] });
function callout(title, text, colour = TEAL) {
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ children: [new TableCell({
    width: { size: W, type: WidthType.DXA },
    borders: { top: { style: BorderStyle.NONE, size: 0, color: WHITE }, bottom: { style: BorderStyle.NONE, size: 0, color: WHITE }, right: { style: BorderStyle.NONE, size: 0, color: WHITE }, left: { style: BorderStyle.SINGLE, size: 36, color: colour } },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: LIGHT }, margins: { top: 100, bottom: 100, left: 200, right: 160 },
    children: [new Paragraph({ spacing: { before: 0, after: 60 }, children: [run(title, { bold: true, color: colour, size: 20 })] }),
      ...[].concat(text).map(t => new Paragraph({ spacing: { before: 0, after: 60, line: 264 }, children: rich(t, { size: 19 }) }))]
  })] })] });
}

// ---------- content ----------
const c = [];

// Title page
c.push(new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ children: [new TableCell({
  width: { size: W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: RED },
  borders: { top: { style: BorderStyle.NONE, size: 0, color: RED }, bottom: { style: BorderStyle.NONE, size: 0, color: RED }, left: { style: BorderStyle.NONE, size: 0, color: RED }, right: { style: BorderStyle.NONE, size: 0, color: RED } },
  margins: { top: 900, bottom: 900, left: 500, right: 500 },
  children: [
    new Paragraph({ spacing: { after: 200 }, children: [run("SOLUTION REVIEW AND IMPLEMENTATION PLAN", { color: WHITE, size: 22, bold: true })] }),
    new Paragraph({ spacing: { after: 240 }, children: [run("SQL Performance Tuning", { color: WHITE, size: 64, bold: true })] }),
    new Paragraph({ spacing: { after: 0 }, children: [run("Using SQL effectively: an evidence-based query performance solution in Power BI and Python", { color: WHITE, size: 28 })] }),
  ] })] })] }));
c.push(gap(), gap());
c.push(T(["Item", "Detail"], [
  ["Document", "Living review and implementation plan (updated at the end of every phase)"],
  ["Version / status", `${VERSION} - ${STATUS}`],
  ["Date", DATED],
  ["Scope", "17 SQL code patterns (access paths, indexes, rewrites, window functions) applied to the retail, subscriber, calendar and census datasets"],
  ["Deliverables", "Governed semantic model and DAX layer; Python DAX validation; Python analytics notebooks; leadership report; documentation"],
  ["Decision sought", "Final sign-off of the delivered solution"],
], [22, 78], { size: 18 }));
c.push(gap());
c.push(callout("How to read this document", [
  "Sections 1 to 6 follow the requested structure (overview, review, methodology, analysis and insights, findings, technical specification). Section 7 holds the roadmap, standards and risks; Section 8 the delivery log; Section 9 the open questions and sign-off checklist.",
  "Figures marked **verified** were measured during this review from the open Power BI model and the offline files in _Data\\raw. Everything else is a plan and will be replaced with verified results as phases complete."]));

c.push(new Paragraph({ children: [new PageBreak()] }));
c.push(new Paragraph({ spacing: { after: 200 }, children: [run("Contents", { size: 36, bold: true, color: RED })] }));
c.push(new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }));

// ---- Plan at a glance
c.push(H1("Plan at a glance"));
c.push(P("This solution turns a set of SQL performance best practices into two things a leadership team can use: **measured evidence** of which query-writing and indexing choices matter on our own data, and the **business answers** those queries were written to produce (active subscriber base, active households, pricing events, holiday demand, data-quality exceptions)."));
c.push(T(["Topic", "Summary"], [
  ["Decision supported", "Where to spend engineering effort: which query patterns to standardise, which indexes to fund, which anti-patterns to ban from the query library, and which rewritten queries can safely replace slow ones in reporting."],
  ["What was found (verified)", "The Power BI model is a raw import: 8 business tables, 7 hidden auto date tables, 801 columns including hidden ones (666 source columns in ZipCensus, since reduced to 13), 9 relationships, **0 measures**, and one blank report page. Offline data reconciles to the model exactly: 192,983 orders, 286,017 order lines, $13,708,896.30 revenue, 5,068,035 subscribers."],
  ["Approach", "Seven gated phases in the order requested: model and DAX, DAX validation in Python, Python analytics notebooks, integration back into Power BI, leadership report, documentation, decision-science walkthrough."],
  ["Key design choice", "The database must not be touched, so performance is measured offline by loading _Data\\raw into two embedded engines inside Python: a row-store with B-tree indexes (SQLite) and a columnar engine (DuckDB). This reproduces the access-path and engine-difference lessons without SQL Server. See open question Q1."],
  ["Size of the build", "85 DAX measures built in 7 display folders (benchmark folder follows in Phase 4), 6 helper and event tables, 14 notebooks, 5 Python result tables returned to Power BI, 10 report pages plus drill-through and glossary."],
  ["Needed from you", "Review of the decision-science walkthrough (Section 6.12) and final sign-off."],
], [22, 78]));

// ---- 1 Solution overview
c.push(H1("1. Solution Overview"));
c.push(H2("1.1 Introduction"));
c.push(P("Query performance is usually discussed as folklore: \"avoid OR\", \"indexes are good\", \"CTEs are slow\". The reference material takes a different position: performance tuning is data analysis. Alternatives should be measured, compared, and matched to the business question. This solution applies that position to 17 code patterns and reports the results at board level."));
c.push(H2("1.2 Business problem"));
c.push(B("Analytical queries that look small can be very expensive. One verified example from this review: joining Orders to ZipCensus on state creates **223,242,930** intermediate rows from 192,983 orders, an inflation of about 1,157 times, before a single number is reported."));
c.push(B("The same question can be written many ways. Without evidence, teams cannot tell which form is correct, which is fast, and which is both."));
c.push(B("Slow queries delay decisions and raise platform cost; wrong-but-fast queries (inflated counts, NULL-unsafe anti-joins) are worse because they go unnoticed."));
c.push(B("Leadership has no single view of which practices deserve investment (indexes, rewrites, window functions) and what each is worth."));
c.push(H2("1.3 Goal"));
c.push(P("Deliver a validated Power BI and Python solution that (a) answers every business question in the 17 reference patterns from the offline data, (b) quantifies the performance difference between the naive and the recommended form of each pattern, and (c) converts the evidence into a ranked set of query standards and index priorities."));
c.push(H2("1.4 Objectives"));
[
  "Build a governed semantic model: correct relationships, a single date table, a _Measures table, and documented DAX for every pattern's business answer.",
  "Prove every DAX measure in Python from the raw offline files, to a tolerance of 1e-9.",
  "Benchmark each naive/recommended query pair with a repeatable protocol and confirm both forms return identical results before comparing speed.",
  "Estimate how runtime scales with data volume and where index use stops paying off.",
  "Return benchmark and analytical outputs to Power BI and present them in a leadership report with a clear recommendation per pattern.",
  "Document the solution end to end, including a decision-science walkthrough for senior management.",
].forEach(t => c.push(N(t)));
c.push(H2("1.5 Hypotheses"));
c.push(P("Each hypothesis has a decision rule fixed now, before analysis. Verdicts will be Supported, Partly supported or Rejected. Speed-up means median runtime of the naive form divided by median runtime of the recommended form. Thresholds are proposals (open question Q8)."));
c.push(T(["ID", "Pillar", "Hypothesis", "Test and decision rule"], [
  ["H1", "Scaling", "A full-scan aggregate grows linearly with rows; an index-edge lookup is near constant.", "Log-log regression of runtime on rows (6 sizes). Supported if scan slope is 0.8-1.2 and indexed slope is below 0.2."],
  ["H2", "Scaling", "Engines differ materially on the same SQL; CTE versus inline form does not.", "Same queries on both engines. Supported if engine ratio is at least 5x on aggregation and CTE vs inline differs by less than 10% within each engine."],
  ["H3", "Scaling", "Removing an unnecessary join and filtering before aggregation cuts work without changing the answer.", "Supported if results are identical and speed-up is at least 1.2x for both examples."],
  ["H4", "Indexing", "An index helps selective predicates but the benefit disappears as selectivity falls.", "Seek vs scan across a selectivity ladder. Supported if speed-up is at least 5x below 1% selectivity and a break-even point exists below 100%."],
  ["H5", "Indexing", "Wrapping an indexed column in a function, arithmetic or type conversion forfeits the index.", "Query plan shows scan for the wrapped form and seek for the bare form, with speed-up of at least 5x."],
  ["H6", "Indexing", "Composite index column order matters once a range predicate is involved.", "Equality-first vs range-first index on the same queries. Supported if equality-first is at least 2x faster on range and sort queries."],
  ["H7", "Rewrites", "Multi-column OR conditions are slower than UNION ALL or split-join rewrites.", "Supported if rewrites return the same rows and are at least 2x faster with indexes in place."],
  ["H8", "Rewrites", "Joining before aggregating inflates rows and cost; pre-aggregation removes both.", "Supported if naive counts are wrong (inflation factor above 1), pre-aggregated counts reconcile to base tables, and speed-up is at least 10x."],
  ["H9", "Rewrites", "NOT EXISTS beats NOT IN on the full table and COUNT(*) = 0 for absence tests.", "Supported if state lists are identical and NOT EXISTS is fastest or within 10% of fastest in both engines."],
  ["H10", "Windows", "Event-based window logic beats calendar-driven correlated counting for active bases.", "Active subscribers (5.07M rows) and active households. Supported if daily counts are identical and speed-up is at least 10x."],
  ["H11", "Windows", "Cumulative-max and carry-forward window rewrites beat correlated lookups.", "Record-price days and most-recent-holiday assignment. Supported if results are identical and speed-up is at least 5x."],
  ["H12", "Business", "Stop rates differ by market for a single start cohort.", "Stop rate with 95% confidence interval by market for the 26 Dec 2005 cohort (4,056 starts, verified). Supported if at least one pair of intervals does not overlap and the gap is at least 2 points."],
  ["H13", "Business", "Order volume changes in the days after a national holiday.", "Event study of orders by days-since-holiday against the same weekday baseline. Supported if the effect is at least 10% with a permutation p-value below 0.05."],
], [6, 10, 38, 46]));

// ---- 2 Review
c.push(H1("2. Review"));
c.push(H2("2.1 Existing Power BI project (verified audit)"));
c.push(P("The open file PBIReport.pbip was audited through the live modelling connection and its saved TMDL files."));
c.push(T(["Table", "Rows", "Columns", "Role in this solution"], [
  ["Orders", "192,983", "11", "Fact: one row per order, 4 Oct 2009 to 20 Sep 2016, revenue $13,708,896.30"],
  ["OrderLines", "286,017", "8", "Fact: one row per order line; 44,852 lines (15.7%) have TotalPrice = 0"],
  ["Customers", "189,559", "4", "Dimension: 156,258 households"],
  ["Products", "4,040", "6", "Dimension: 9 product groups (ARTWORK 3,300 products)"],
  ["Campaigns", "239", "5", "Dimension: 13 channels"],
  ["Subscribers", "5,068,035", "10", "Fact: subscriber start/stop, 3 markets; 2,677,076 stopped, 2,390,959 active"],
  ["Calendar", "36,890", "27", "Date table 1950 to 2050 with holiday attributes (909 national holiday days)"],
  ["ZipCensus", "32,989", "666", "Census by ZIP: 51 state codes, population 309,122,569"],
  ["7 hidden auto date tables", "-", "8 each", "Created by Auto date/time; redundant once Calendar is the date table"],
], [22, 12, 10, 56]));
c.push(gap());
c.push(P("**Gaps to close in Phase 1:**", { keepNext: true }));
c.push(B("**No measures.** The model has 0 measures and no _Measures table; every number today relies on implicit column sums."));
c.push(B("**Missing relationships.** Orders is not related to Customers, Calendar or ZipCensus; Subscribers and OrderLines dates are related only to hidden auto date tables. Existing relationships: OrderLines to Orders, OrderLines to Products, Orders to Campaigns."));
c.push(B("**Auto date/time is on**, adding 7 hidden tables. Calendar should be the single marked date table."));
c.push(B("**ZipCensus carries 666 source columns**; the patterns use fewer than 10 (zcta5, Stab, County, TotPop, MedianHHInc, MedianFamInc and a few more). The rest add size and noise."));
c.push(B("**Summarisation defaults are unsafe**: Calendar Year and Month, and several ID columns, default to Sum or Count."));
c.push(B("**All partitions point to SQL Server** (localhost, SQLBook). The data is already imported; the plan never refreshes these tables, and new tables in Phase 4 are loaded from CSV only."));
c.push(B("**Report**: one blank page (1920 x 1080), default theme. Nothing to keep; it will be replaced."));
c.push(H2("2.2 Offline data (verified profile)"));
c.push(P("All nine files in _Data\\raw were profiled directly. Row counts and revenue match the model for every table loaded in Power BI."));
c.push(T(["Finding", "Evidence", "Consequence"], [
  ["Manifest is incomplete", "_manifest.csv lists only Calendar and Subscribers; 9 files are present. The extract script notes it was limited for an earlier solution.", "Regenerate the manifest offline (rows, columns, bytes, SHA-256) in Phase 1. No database connection needed (Q6)."],
  ["ZipCounty is not in the model", "42,092 rows, 12 columns; no reference pattern uses it.", "Keep out of scope unless requested (Q5)."],
  ["Orders without a customer record", "3,424 orders have a CustomerId not in Customers.", "Appear under a blank customer in Power BI; handled explicitly in DAX validation and household counts."],
  ["Unrecognised states", "41 state values in Orders are not in ZipCensus (3,154 orders), including Canadian provinces, military codes, '.', and a NUL character.", "This is the answer to Pattern 10 and feeds the data-quality page."],
  ["ZIP codes not in census", "6,513 orders.", "Reported on the data-quality page; affects income-based filters (Pattern 9)."],
  ["Placeholder categories", "PaymentType '??' on 313 orders; product group '#N/A' on 1 product.", "Kept and labelled, not removed."],
  ["Join inflation", "Orders joined to ZipCensus on state = 223,242,930 rows.", "Headline example for Pattern 11; the naive query is run on a sample only (risk R4)."],
  ["Subscriber dates", "Starts from 2 Jan 1958 to 28 Dec 2006; latest stop 28 Dec 2006.", "Reference date for censoring fixed at 31 Dec 2006, as in the source (Q7)."],
], [22, 43, 35]));
c.push(H2("2.3 Reference material and its practical relevance"));
c.push(P("The reference chapter (\"Performance Is the Issue: Using SQL Effectively\") contributes 17 code patterns, each with a business or research question. The table shows how each applies to this data."));
c.push(T(["#", "Code pattern", "Business / research question", "Tables", "Why it matters in practice"], [
  ["1", "Order growth and access paths", "How does runtime grow with volume?", "OrderLines", "Capacity planning: linear vs constant cost"],
  ["2", "Engine differences and CTEs", "Do CTEs or DISTINCT counts cost more? Do engines agree?", "Orders", "Portability of query standards across platforms"],
  ["3", "Performance improvement 101", "How much work do unnecessary joins and late filters add?", "Orders, Customers, ZipCensus", "Cheapest wins, no infrastructure needed"],
  ["4", "Index creation and equality access", "When does a single-column index help?", "OrderLines", "Basis for any index investment"],
  ["5", "Indexes for ordering and aggregation", "Can indexes serve TOP, ties, GROUP BY, MIN/MAX?", "OrderLines", "Top-N and ranking reports"],
  ["6", "Sargability and thrashing", "Which predicate forms defeat an index?", "Orders, ZipCensus, OrderLines", "Most common silent performance bug"],
  ["7", "Composite indexes, one table", "How should column order follow filters, groups and sorts?", "OrderLines, Subscribers", "Also yields stop rate by market with confidence intervals"],
  ["8", "Composite indexes across joins", "Which table should drive a join?", "Orders, Customers, OrderLines, Products", "Monthly average price for calendars and books"],
  ["9", "Rewriting OR conditions", "When is OR harmful and what replaces it?", "Orders, OrderLines, Calendar, ZipCensus", "Holiday shipping/billing lines; orders from high-income ZIPs"],
  ["10", "Anti-joins for unrecognised states", "Which order states are not valid?", "Orders, ZipCensus", "Reference-data quality control"],
  ["11", "GROUP BY inflation", "How do joins inflate counts?", "Orders, ZipCensus", "Correctness of every joined KPI"],
  ["12", "Zero-count anti-existence", "Which states never ordered the most popular product?", "Orders, OrderLines", "Distribution gaps; absence tests"],
  ["13", "Window shares by state", "What share of state population is each ZIP?", "ZipCensus", "Market concentration"],
  ["14", "Active subscribers by day", "How many subscribers are active each day?", "Subscribers, Calendar", "Core base KPI over 5.07M rows"],
  ["15", "Active households, rolling window", "How many households ordered in the last 365 days?", "Orders, Customers, Calendar", "Customer-base health"],
  ["16", "Record-setting prices", "How often does each product reach a new maximum price?", "OrderLines", "Price-change monitoring"],
  ["17", "Most recent holiday", "Which holiday most recently preceded each order?", "Orders, Calendar", "Holiday demand effects"],
], [4, 20, 30, 20, 26]));
c.push(gap());
c.push(callout("Relevance beyond SQL", "Power BI's engine is columnar, like the second benchmark engine. The same principles apply to DAX and Power Query: filter early, avoid row multiplication, prefer set-based logic to row-by-row lookups, keep column cardinality low. Where a pattern has a DAX equivalent, the plan measures that too (technique T27)."));

// ---- 3 Methodology
c.push(H1("3. Methodology"));
c.push(H2("3.1 Pillars"));
c.push(T(["Pillar", "Scope", "Code patterns", "Leadership question"], [
  ["P1 Scaling and access paths", "Complexity, engine differences, basic hygiene", "1, 2, 3", "How does cost grow as data grows, and what is free to fix?"],
  ["P2 Indexing and sargability", "Single and composite indexes, predicates that use or defeat them", "4, 5, 6, 7, 8", "Which indexes are worth funding, and when do they stop helping?"],
  ["P3 Query rewrites and correctness", "OR, anti-joins, join inflation, absence tests", "9, 10, 11, 12", "Which query forms should be banned or standardised?"],
  ["P4 Window functions and event logic", "Shares, running totals, intervals, carry-forward", "13, 14, 15, 16, 17", "Where does set-based logic replace repeated lookups?"],
  ["P5 Business outcomes", "The answers the queries produce", "7, 8, 10, 12-17", "What do the tuned queries tell us about the business?"],
], [22, 30, 14, 34]));
c.push(H2("3.2 Analytics techniques catalogue"));
c.push(P("Priority 1 = required for the leadership report; 2 = strengthens the evidence; 3 = optional extension. Tool indicates where the technique is implemented."));
c.push(T(["ID", "Pillar", "Technique", "Purpose", "Data needed", "Tool", "Pri"], [
  ["T01", "P1", "Benchmark harness (repeats, median, warm cache)", "Reliable runtime per query variant", "All tables", "Python", "1"],
  ["T02", "P1", "Result-equivalence check", "Prove naive and tuned forms return the same rows before timing", "All query pairs", "Python", "1"],
  ["T03", "P1", "Scaling curve and log-log regression", "Estimate complexity exponent per access path", "OrderLines at 6 sizes", "Python", "1"],
  ["T04", "P1", "Complexity simulation O(1), O(n), O(n log n)", "Explain growth to non-specialists", "Synthetic", "Python", "2"],
  ["T05", "P1", "Engine comparison (row-store vs columnar)", "Show that engines differ on identical SQL", "Orders, OrderLines", "Python", "1"],
  ["T06", "P1", "CTE vs inline vs temp-table A/B test", "Test the CTE performance claim", "Orders", "Python", "2"],
  ["T07", "P1", "Pipeline row-count audit", "Quantify rows processed at each stage (late filter, extra join)", "Orders, Customers, ZipCensus", "Both", "1"],
  ["T08", "P2", "Selectivity profile and histogram", "Value distribution that drives index usefulness", "OrderLines TotalPrice, NumUnits", "Both", "1"],
  ["T09", "P2", "Seek vs scan break-even analysis", "Find the selectivity where an index stops paying", "OrderLines", "Python", "1"],
  ["T10", "P2", "Query-plan capture and classification", "Record scan / seek / covering / sort per variant", "All index queries", "Python", "1"],
  ["T11", "P2", "Top-N and ties analysis", "Cost of TOP with ORDER BY as N grows; tie frequency", "OrderLines", "Both", "2"],
  ["T12", "P2", "Sargability audit", "Function, arithmetic and type-conversion predicates vs bare column", "Orders, OrderLines, ZipCensus", "Python", "1"],
  ["T13", "P2", "Composite-index candidate matrix", "Score index column orders against filters, groups and sorts", "OrderLines, Subscribers", "Python", "1"],
  ["T14", "P2", "Join-driver and covering-index test", "Which table drives; value of covering indexes", "Orders, Customers, OrderLines, Products", "Python", "2"],
  ["T15", "P5", "Proportion with normal-approximation confidence interval", "Stop rate by market for a start cohort", "Subscribers", "Both", "1"],
  ["T16", "P5", "Conditional average price by product group and month", "Calendar and book price trend", "Orders, OrderLines, Products", "Both", "2"],
  ["T17", "P3", "OR vs UNION ALL vs split-join benchmark", "Value of rewriting OR; duplicate-risk check", "Orders, OrderLines, Calendar, ZipCensus", "Python", "1"],
  ["T18", "P3", "Anti-join domain validation", "Unrecognised states; NULL-safety of NOT IN", "Orders, ZipCensus", "Both", "1"],
  ["T19", "P3", "Join inflation factor and reconciliation", "Detect and size over-counting", "Orders, ZipCensus", "Both", "1"],
  ["T20", "P3", "Absence test and exclusion matrix", "States without the most popular product; generalised to top products", "Orders, OrderLines, Products", "Both", "1"],
  ["T21", "P4", "Share of group total and concentration (Lorenz, Gini, top-N share)", "Population concentration by state", "ZipCensus", "Both", "1"],
  ["T22", "P4", "Event table with running sum", "Daily active subscribers; starts vs stops decomposition", "Subscribers, Calendar", "Both", "1"],
  ["T23", "P4", "Interval merging with LAG / LEAD", "Rolling 365-day active households", "Orders, Customers", "Both", "1"],
  ["T24", "P4", "Cumulative maximum and change detection", "Record-price days per product", "OrderLines", "Both", "1"],
  ["T25", "P4", "Carry-forward (as-of) join", "Most recent national holiday per order", "Orders, Calendar", "Both", "1"],
  ["T26", "P5", "Holiday event study with permutation test", "Demand change after national holidays", "Orders, Calendar", "Python", "2"],
  ["T27", "P1-P4", "DAX twin timing (naive vs optimised measure)", "Show the same principles in the Power BI engine", "Model", "Power BI", "2"],
  ["T28", "P5", "Changepoint and anomaly scan on active base", "Flag unusual movements in subscriber base", "Subscribers events", "Python", "3"],
  ["T29", "All", "Bootstrap confidence interval for speed-up", "Uncertainty on every performance claim", "Benchmark runs", "Python", "1"],
  ["T30", "All", "Pattern scorecard and prioritisation", "Rank patterns by speed-up, correctness risk and effort", "All results", "Both", "1"],
], [5, 6, 24, 27, 22, 9, 4], { size: 15 }));
c.push(H2("3.3 How each analysis is run"));
c.push(B("**Unit of analysis.** One benchmark observation = one timed execution of one query variant on one engine at one data size. One business observation = the grain of the pattern (day, product, state, market, order)."));
c.push(B("**Engines.** A row-store with B-tree indexes for access-path and index patterns; a columnar engine for engine-difference and large-scan patterns. Both run inside Python against the offline files. The database is never connected."));
c.push(B("**Protocol.** One warm-up run discarded, then 7 timed runs; report median and interquartile range; single thread setting recorded; machine specification recorded once; queries materialise their full result so that lazy evaluation cannot flatter a variant."));
c.push(B("**Correctness first.** Every naive/tuned pair passes a result-equivalence check (row count and order-independent checksum) before its timings are compared. A faster query with a different answer is reported as a correctness finding, not a speed-up."));
c.push(B("**Effect size over p-value.** Performance is judged on speed-up ratios with bootstrap 95% intervals and on practical thresholds fixed in Section 1.5. Statistical tests are used only for the two business hypotheses."));
c.push(B("**Heavy naive queries.** Where the naive form is infeasible at full size (for example 223 million intermediate rows, or a correlated count over 5.07M subscribers for many days), it is run at smaller sizes and extrapolated with the fitted scaling curve; the extrapolation is labelled as such."));
c.push(B("**Independent cross-checks.** Each business answer is computed three ways: SQL in the embedded engine, pandas, and DAX. All three must agree."));
c.push(B("**Reproducibility.** Fixed seed, pinned requirements, fixed reference dates (1 Oct 2016 for order recency, 31 Dec 2006 for open subscriptions), notebooks run top to bottom in fresh processes."));
c.push(B("**Caveat stated up front.** Absolute timings from embedded engines on one laptop are not SQL Server timings. The transferable results are the ratios, the scaling exponents, the plan shapes and the correctness findings."));

// ---- 4 Analysis & Insights
c.push(H1("4. Analysis and Insights: Proposed Report"));
c.push(H2("4.1 Page standard"));
c.push(B("Canvas 1280 x 720. Red header band with page title and the business question in one line."));
c.push(B("Left-to-right page navigator; global slicers (pillar, code pattern, engine; year or market on business pages)."));
c.push(B("One computed headline sentence, a row of 4 to 5 KPI cards, then 4 to 8 core visuals. Method note and data as-of card in the footer."));
c.push(B("Colours: red for header and alerts only, dark grey for the naive variant, teal for the recommended variant, neutral greys elsewhere. Values formatted as K / M; milliseconds and speed-up to one decimal."));
c.push(B("No brand names, logos or references to how the report was produced."));
c.push(H2("4.2 Proposed pages"));
c.push(T(["#", "Page", "Business question", "Core visuals", "Techniques"], [
  ["1", "Executive summary", "Which practices matter most and what should we do?", "Pattern scorecard (speed-up, verdict, effort); KPI cards (patterns tested, median speed-up, correctness issues found); ranked bar of speed-up by pattern; hypothesis verdict table", "T29, T30"],
  ["2", "Scaling and engines", "How does cost grow with data, and do engines agree?", "Runtime vs rows (log scale) by access path; scaling exponent cards; engine comparison bars; rows-processed funnel for late filter and extra join", "T03-T07"],
  ["3", "Index lab", "When does an index pay off?", "Price selectivity histogram with What-if threshold; seek vs scan break-even line; plan-type matrix; top-N cost curve; sargable vs non-sargable bars", "T08-T12"],
  ["4", "Composite indexes and joins", "Which index design fits which query?", "Candidate-index heat map (query x index); stop rate by market with confidence bands; monthly average price for calendars and books", "T13-T16"],
  ["5", "Rewrite lab", "Which query forms should we replace?", "Naive vs rewrite bars per pattern; join inflation factor by state; unrecognised states table; states-without-top-product map or matrix", "T17-T20"],
  ["6", "Subscriber base", "How large is the active base and what moves it?", "Daily active subscribers line; starts vs stops columns; base by market; naive vs event-method runtime card", "T22, T28"],
  ["7", "Household activity", "How many households are active on a rolling year?", "Rolling 365-day active households line vs monthly orders; entries and exits; What-if window length", "T23"],
  ["8", "Prices and holidays", "How often do prices reach new highs, and do holidays move demand?", "Distribution of record-price days per product; top products by price resets; orders by days since holiday; most-recent-holiday table", "T24-T26"],
  ["9", "Geography and data quality", "Where is population concentrated and where is our data wrong?", "ZIP share of state population (top ZIPs, concentration curve); unmatched states and ZIPs; orders without customer record; placeholder categories", "T18, T21"],
  ["10", "Glossary and method", "What do the terms and measures mean?", "Definitions, benchmark protocol, caveats, data as-of", "-"],
  ["DT", "Pattern detail (drill-through)", "What exactly was tested for this pattern?", "Variants, plan type, runs, median, interval, result-match flag, recommendation text", "T01, T02, T10"],
], [4, 15, 22, 46, 13]));
c.push(H2("4.3 Walkthrough for a board reader"));
c.push(B("**Start on page 1.** The headline states how many of the 17 patterns produced a material speed-up and how many exposed a correctness risk. The scorecard ranks them."));
c.push(B("**Pages 2 to 5 are the evidence**, one pillar each. Every chart puts the naive form in grey next to the recommended form in teal, so the reader never needs to read SQL."));
c.push(B("**Pages 6 to 9 are the business answers** the tuned queries deliver, computed in DAX and cross-checked in Python."));
c.push(B("**Drill-through** from any pattern to its test detail for the technical audience."));

// ---- 5 Findings
c.push(H1("5. Findings and Conclusion (Expected Outcomes)"));
c.push(P("This section lists what the solution is expected to show and how success will be judged. It will be rewritten with verified results after Phases 3 and 4."));
c.push(T(["Expected outcome", "Success test", "Decision it informs"], [
  ["A ranked scorecard of 17 patterns by speed-up and correctness risk", "Every pattern has a verdict backed by a passed equivalence check and a bootstrap interval", "Which standards go into the query style guide first"],
  ["Scaling exponents for scan, sort and indexed access", "H1 decided; fitted curves reproduce held-out sizes within 20%", "Capacity planning as tables grow"],
  ["An index break-even selectivity for this data", "H4 decided with a stated break-even percentage", "Which indexes to fund and which to refuse"],
  ["A list of predicate forms that defeat indexes", "H5 decided from plans, not timings alone", "Code-review checklist"],
  ["Quantified cost of join inflation and the pre-aggregation fix", "H8 decided; counts reconcile to base tables", "KPI correctness controls"],
  ["Evidence on window/event rewrites at 5.07M rows", "H10, H11 decided; daily counts identical between methods", "Replacement of slow base-count queries in reporting"],
  ["Business answers: active base, active households, record prices, holiday effect, stop rate by market", "DAX = Python = SQL for every figure", "Commercial monitoring pages for leadership"],
  ["A data-quality exception list", "Unrecognised states (41, verified), unmatched ZIPs (6,513 orders, verified), orders without customers (3,424, verified)", "Reference-data clean-up priorities"],
], [36, 36, 28]));
c.push(gap());
c.push(callout("Strategic summary (provisional)", "The expected conclusion is that most gains come from writing queries that do less work (early filters, no unnecessary joins, pre-aggregation, set-based window logic), that indexes pay only for selective, sargable predicates, and that correctness risks (inflated counts, unsafe anti-joins) are at least as important as speed. The solution will confirm or reject each of these on the project's own data.", RED));

// ---- 6 Technical spec
c.push(H1("6. Technical Specification"));
c.push(H2("6.1 Semantic model changes (Phase 1)"));
c.push(T(["Area", "Change", "Reason"], [
  ["Backup", "Copy PBIReport.SemanticModel\\definition and PBIReport.Report\\definition to _backup\\ before any change", "Reversibility"],
  ["Date table", "Mark Calendar as the date table; turn off Auto date/time (removes 7 hidden tables)", "Single, governed time axis (Q4)"],
  ["Relationships (new)", "Orders[CustomerId] to Customers; Orders[OrderDate] to Calendar (active); OrderLines[ShipDate], OrderLines[BillDate], Subscribers[StartDate], Subscribers[StopDate] to Calendar (inactive, used with USERELATIONSHIP); Orders[ZipCode] to ZipCensus[zcta5]", "Patterns 8, 9, 14, 15, 17 need them"],
  ["Relationships (kept)", "OrderLines to Orders, OrderLines to Products, Orders to Campaigns", "Already correct"],
  ["ZipCensus", "Hide or remove unused columns after an approved removal list (about 650 of 666)", "Model size and usability (Q3)"],
  ["Column hygiene", "Summarise-by None on keys, Year, Month and day counters; hide keys; currency and date formats", "Prevent accidental sums"],
  ["Calculated columns", "Orders[Is Recognised State]; OrderLines[Is Free Line]; OrderLines[Price Band]; Subscribers[Is Stopped]; Calendar[Is National Holiday]; Calendar[Year Month] with sort key", "Grains for the patterns"],
  ["Helper tables", "_Measures; Pattern (17 rows: number, name, pillar, question, sort); Price Threshold (What-if); Active Window Days (What-if, default 365)", "Navigation, slicers, parameters"],
  ["Source queries", "Left unchanged and never refreshed; new tables in Phase 4 come from CSV through a folder parameter", "\"Do not connect to the database\""],
], [16, 56, 28]));
c.push(H2("6.2 Measures to create"));
c.push(P("All measures live in _Measures with a description and format string; ratios use DIVIDE; time measures are guarded by the last data date. Final names are confirmed in Phase 1; the catalogue is exported to the appendix of this document."));
c.push(T(["Folder", "Measures (planned)", "Count"], [
  ["00 Base", "Orders; Order Revenue; Order Lines; Line Revenue; Units; Customers; Households; Products; Subscribers; ZIP Codes; Population; Last Order Date; Last Subscriber Date", "13"],
  ["01 Narrative", "Headline text per page (10); Data As-Of text", "11"],
  ["02 Scaling and hygiene", "Max Line Price; Min Non-Free Line Price; Free Lines; Free Line %; Distinct Payment Types; Recent Orders (100 days to reference date); Orders with Customer Match; Orders without Customer; ZIP Rows for States starting with selected letter", "9"],
  ["03 Index and selectivity", "Lines at Price Threshold; Selectivity %; Lines Price 100-200; Lines Price In List; Top-2 Price Tie Lines; Lines Free and Multi-Unit; Starts; Stops; Stop Rate; Stop Rate Std Error; Stop Rate CI Lower; Stop Rate CI Upper; Avg Calendar Unit Price under 100; Avg Book Unit Price under 100", "14"],
  ["04 Rewrites and data quality", "Orders MA or NY; Lines Boston or Miami (paid); Holiday Ship-or-Bill Lines; High-Income ZIP Orders; Unrecognised State Orders; Unrecognised States; ZIPs in State; Join Inflation Rows; Inflation Factor; Orders ZIP Not in Census; States without Top Product; Top Product Orders", "12"],
  ["05 Windows and events", "ZIP Share of State Population; Top ZIP Share; Active Subscribers; Subscriber Starts; Subscriber Stops; Net Subscriber Change; Active Households (rolling window); Household Entries; Household Exits; Record Price Days; Products by Record Count; Most Recent Holiday; Days Since Holiday; Orders per Day", "14"],
  ["06 Benchmarks (Phase 4)", "Median Runtime ms; Naive Runtime ms; Tuned Runtime ms; Speed-up x; Speed-up CI Lower; Speed-up CI Upper; Scaling Exponent; Result Match; Patterns Tested; Patterns Supported; Hypothesis Verdict", "11"],
  ["09 Helpers", "Selected Price Threshold; Selected Window Days; colour measures (verdict, naive/tuned); blank guards", "6"],
  ["Total", "", "about 90"],
], [20, 72, 8]));
c.push(H2("6.3 Python structure"));
c.push(T(["Path", "Contents"], [
  ["_DaxValidation\\", "00_dax_validation.ipynb; pipeline.py (rebuild tables from _Data\\raw with the model's rules); dax_engine.py (one function per measure); reference\\ (measure catalogue and DAX query results with manifest); results\\ (scorecard, discrepancy log, coverage)"],
  ["_PythonNotebook\\", "Notebooks 01 to 14; sqlperf\\ library (config, io, engines, bench, stats, viz, report); _Data\\ (parquet layers and embedded database files); outputs\\; images\\; requirements.txt; README.md; run_notebooks.py"],
  ["_staging\\", "build_report.py; validate_pbir.py; generated pages (Phase 5)"],
  ["_backup\\", "Model and report definitions before each phase"],
  ["_doc\\", "This plan (.docx) and build\\ generator; final documentation and decision-science report (.docx and .pdf)"],
], [22, 78]));
c.push(gap());
c.push(T(["Notebook", "Code patterns", "Content"], [
  ["01_data_preparation", "-", "Ingest _Data\\raw, type and clean, load both engines, parquet layers, data dictionary, reconcile to Power BI"],
  ["02_method_crosschecks", "-", "Benchmark harness calibration (timer noise, repeat count), equivalence checker, SQL = pandas = DAX for base figures"],
  ["03_scaling_access_paths", "1", "Scaling curves, log-log regression, complexity simulation (H1)"],
  ["04_engine_differences_cte", "2", "Engine comparison, CTE vs inline, distinct-count cost (H2)"],
  ["05_performance_101", "3", "Unnecessary join, WHERE vs HAVING, DISTINCT and UNION costs (H3)"],
  ["06_index_basics_ordering", "4, 5", "Selectivity, seek vs scan break-even, covering, top-N, ties, MIN/MAX (H4)"],
  ["07_sargability_thrashing", "6", "Function, arithmetic and conversion predicates; when an index loses (H5)"],
  ["08_composite_indexes_joins", "7, 8", "Candidate-index matrix, join driver, stop rate with confidence interval, average price by group (H6, H12)"],
  ["09_or_rewrites", "9", "OR vs UNION ALL vs split joins vs separate subqueries (H7)"],
  ["10_antijoin_inflation_absence", "10, 11, 12", "Unrecognised states, inflation factor, NOT EXISTS vs COUNT = 0 (H8, H9)"],
  ["11_window_shares", "13", "Share of state population, concentration measures"],
  ["12_active_base_events", "14, 15", "Active subscribers and households: calendar method vs event method (H10)"],
  ["13_price_records_holidays", "16, 17", "Record-price days, most recent holiday, holiday event study (H11, H13)"],
  ["14_consolidated_exports", "-", "Exports for Power BI, hypothesis register, manifests with checksums"],
], [26, 12, 62]));
c.push(H2("6.4 Python outputs returned to Power BI (Phase 4)"));
c.push(T(["File", "Grain", "Key columns", "Model treatment"], [
  ["benchmark_results.csv", "Pattern x variant x engine x data size", "pattern_no, variant, variant_type (naive/tuned), engine, n_rows, median_ms, iqr_ms, plan_type, result_match", "Related to Pattern on pattern_no"],
  ["pattern_summary.csv", "One row per pattern", "pattern_no, speedup, ci_low, ci_high, scaling_exponent, verdict, recommendation, sort keys", "1:1 with Pattern"],
  ["hypothesis_results.csv", "One row per hypothesis", "id, pillar, statement, rule, statistic, verdict", "Disconnected"],
  ["analytics_results.csv", "Long: result_set x item x series", "result_set, item, series, value, sort orders", "Disconnected, filtered per visual"],
  ["scaling_curves.csv", "Access path x data size", "access_path, n_rows, median_ms, fitted_ms", "Disconnected"],
], [20, 20, 40, 20]));
c.push(P("Tables are read through one Power Query folder parameter, typed with an explicit culture, with sort-order columns built in Power Query. Only the new tables are refreshed.", { before: 120 }));
c.push(H2("6.5 Report build (Phase 5)"));
c.push(B("Pages and visuals generated by script as PBIR JSON, validated against the published schemas, and checked so that every field reference exists in the saved model."));
c.push(B("Theme file CorporateRed.json registered in the report; the existing blank page is removed."));
c.push(B("Installed with Power BI Desktop closed, then reopened and inspected page by page."));

c.push(H2("6.6 Phase 1 as built (verified)"));
c.push(P("Built in the open model through the live modelling connection on 16 November 2026. Only calculation refreshes were run; no table was reloaded from the database."));
c.push(T(["Item", "As built"], [
  ["Backup", "_backup\\phase1_before_20261116\\ (model and report definitions, original manifest) and a zip copy"],
  ["Data manifest", "_Data\\raw\\_manifest.csv regenerated offline for all 9 files (rows, columns, bytes, SHA-256)"],
  ["Date table", "Calendar marked as the date table"],
  ["Relationships added (11)", "Orders to Customers, Calendar (active) and ZipCensus; OrderLines ShipDate and BillDate to Calendar (inactive); Subscribers StartDate and StopDate to Calendar (inactive); Household Activity Order Date (active) and Exit Date (inactive) to Calendar; Product Price History to Products and Calendar"],
  ["Calculated columns (12)", "Calendar: Year Month, National Holiday Date, Most Recent National Holiday Date, Most Recent National Holiday, Days Since National Holiday. Orders: Is Recognised State. OrderLines: Is Free Line, Price Band, Price Band Sort. Subscribers: Has Valid Dates. Products: Record Price Days"],
  ["Helper and event tables (6)", "_Measures; Pattern (17 rows); Price Threshold; Active Window Days; Household Activity (187,468 rows: household x order date with previous/next order, entry flag, exit date); Product Price History (86,422 rows: product x ship date with running maximum and record flag)"],
  ["Measures (85)", "00 Base 15; 01 Narrative 7; 02 Scaling and Hygiene 9; 03 Index and Selectivity 16; 04 Rewrites and Data Quality 13; 05 Windows and Events 18; 09 Helpers 7. Every measure has a description; every numeric measure has a format string. Folder 06 Benchmarks and three benchmark headlines follow in Phase 4"],
  ["Column hygiene", "Summarise-by None on keys and numeric attributes; technical keys hidden; month and weekday names sorted by number"],
], [24, 76]));
c.push(gap());
c.push(P("**Test results.** All 85 measures return without error at total, year, day, market and state grain. Selected values, each confirmed by an independent SQL calculation on the offline files:", { keepNext: true }));
c.push(T(["Measure", "Value", "Check"], [
  ["Orders / Order Revenue / Order Lines / Units", "192,983 / $13,708,896.30 / 286,017 / 435,384", "Match"],
  ["Free Lines (TotalPrice = 0) / Free Line %", "44,852 / 15.7%", "Match"],
  ["Join Inflation Rows / Factor", "223,242,930 / 1,156.8x", "Match"],
  ["Unrecognised States / Orders", "41 / 3,154", "Match"],
  ["Orders ZIP Not in Census / Orders without Customer", "6,513 / 3,424", "Match"],
  ["States without Top Product (product 12820)", "21 of 92", "Match"],
  ["Holiday Ship-or-Bill Lines", "8,813", "Match"],
  ["Active Subscribers on 1 Jan 2006 / 7 Jan 2006", "2,742,965 / 2,737,427", "Match; event and scan methods equal in all 588 months"],
  ["Active Households on 10 Oct 2009 / 15 Jun 2012 / 20 Sep 2016", "563 / 20,807 / 25,461", "Match; event and calendar methods equal"],
  ["Stop rate, 26 Dec 2005 cohort", "Gotham 35.2%, Metropolis 34.0%, Smallville 20.9%", "Match"],
  ["Record Price Days / Price Increase Days", "6,023 / 1,983", "Match"],
], [44, 34, 22]));
c.push(gap());
c.push(P("**Findings and deviations recorded in Phase 1:**", { keepNext: true }));
c.push(B("**181 subscribers have no start date and one stops before it starts.** DAX treats a blank date as earlier than any date, so the first version of the active-base measures counted 172 more subscribers than the SQL definition. Fixed with a Has Valid Dates column; these 182 rows are excluded from active-base measures and reported as a data-quality item."));
c.push(B("**The reference event query for active households is off by one day.** It removes a household on day 365 after its order, while the calendar query still counts it that day. The model uses day 366 so that both methods agree; the notebook will document the difference."));
c.push(B("**The two record-price queries in the reference do not return the same thing.** The window form counts each product's first ship date as a record (6,023); the correlated form does not (1,983). Both are provided as separate measures."));
c.push(B("**Sort-order and grouping columns are DAX calculated columns, not Power Query columns.** Changing Power Query would force a reload from the database, which is not allowed. Each sort column is derived only from source columns, so no circular dependency arises."));
c.push(B("**Measures are held in one _Measures table** with numbered folders, as requested, rather than distributed across fact tables."));
c.push(B("**Seven headline measures were built, not ten.** The executive, scaling and benchmark headlines depend on Phase 3 results and are added in Phase 4."));
c.push(P("**Phase 1 gate items, closed 16 November 2026:**", { keepNext: true }));
c.push(B("**Saved.** The model was saved in Power BI Desktop; the TMDL files on disk show 85 measures and 14 relationships."));
c.push(B("**Auto date/time switched off.** The seven hidden auto date tables are gone; Calendar is the only date table."));
c.push(B("**ZipCensus reduced from 666 to 13 columns** (approved): state, zcta5, ZIPName, County, Stab, Latitude, Longitude, LandSQMI, TotPop, TotHHs, MedianAge, MedianHHInc, MedianFamInc. The previous table definition is kept in _backup\phase1_before_20261116\ZipCensus_before_column_removal.tmdl. All 85 measures were retested after the removal with unchanged values. The source query still returns every column, so if this table is ever reloaded from the database the removed columns must not be re-added."));
c.push(B("**Column removal saved to disk** (ZipCensus.tmdl now holds 13 columns)."));

c.push(H2("6.7 Phase 2 as built: DAX validation (verified)"));
c.push(P("Every measure was re-implemented in Python and compared with Power BI at 25 reporting grains. The validation runs from files only; Power BI is needed only to refresh the reference values."));
c.push(T(["Item", "Result"], [
  ["Measures in model / implemented in Python / passing", "85 / 85 / 85"],
  ["Cells compared (one measure in one filter context)", "55,845, all matching"],
  ["Largest numeric difference", "0 (tolerance 1e-9)"],
  ["Grains", "Total; year; year-month; day; order state; product group; market x channel for one start cohort; market x rate plan; payment type x year; price band; price-threshold parameter; active-window parameter x year; census state including the blank row; campaign channel; days since holiday; customer gender including empty and blank; record-price-day count; product sample; order sample; date validity; weekday; state x year; recognised-state flag; holiday type; stop type x year"],
  ["Weakest coverage", "Every measure has at least 210 non-blank cells"],
  ["Tables rebuilt from _Data\raw", "14 tables including both event tables; all row counts equal the model; order revenue = line revenue = $13,708,896.30"],
  ["Deliverables", "_DaxValidation\: 00_dax_validation.ipynb (executed, 0 errors), pipeline.py, dax_engine.py, cases.py, validate.py, export_reference.ps1, README.md, reference\ (catalogue, queries, results, manifest), results\ (summary, scorecards, coverage, discrepancy and remediation logs)"],
], [34, 66]));
c.push(gap());
c.push(P("**Remediation log.** The first run matched 54,525 of 55,845 cells. The 1,320 mismatches came from two defects, both in the Python engine; no DAX change was needed in this phase.", { keepNext: true }));
c.push(T(["ID", "Measures", "Classification", "Finding and action"], [
  ["R01", "Active Subscribers (both methods), Subscriber Starts", "DAX logic defect (Phase 1)", "Blank start dates counted as active; fixed in the model in Phase 1 with Has Valid Dates."],
  ["R02", "Households, Headline Households", "Python engine defect", "The engine counted the relationship blank row in DISTINCTCOUNT (156,259 against 156,258). A probe query confirmed that the model does not count it; engine corrected."],
  ["R03", "Stop Rate Std Error and both confidence bounds", "Python engine defect", "For cohorts with starts but no stops DAX returns BLANK, not 0, because BLANK propagates through multiplication, DIVIDE and SQRT; engine corrected."],
], [6, 26, 20, 48]));
c.push(gap());
c.push(P("**Notes for later phases.** The reference values are exported with the client library that ships with DAX Studio. Three headline measures and the benchmark folder are added in Phase 4; they must then be added to dax_engine.py as well, because the notebook fails if any model measure lacks a Python implementation."));

// Phase 3 as-built section, generated from the notebook outputs
eval(fs.readFileSync(path.join(__dirname, "phase3_section.js"), "utf8"));

c.push(H2("6.9 Phase 4 as built: Python results in Power BI (verified)"));
c.push(P("The notebook exports were added to the semantic model on 17 November 2026 through the live modelling connection. Only the five new tables were refreshed; they read local CSV files and no database was contacted."));
c.push(T(["Item", "As built"], [
  ["Parameter", "Python Outputs Folder (Power Query text parameter) = _PythonNotebook\outputs\; every new table reads its CSV through it, with an explicit en-US culture"],
  ["Tables (5)", "Benchmark Results (286 rows: one per timed variant); Pattern Summary (17: headline speed-up, interval, gain class, verdicts, correctness finding, recommendation); Hypothesis Results (13); Analytics Results (1,429 plotted points in 39 result sets); Scaling Curves (30)"],
  ["Sort orders", "Built in Power Query, not DAX: test, variant role, engine, gain class, hypothesis, verdict, result set, item, series, access path. In Analytics Results each item and series label carries invisible zero-width characters (one per result set) so that every label has exactly one sort value (715 items, 73 series)"],
  ["Relationships (2)", "Pattern Summary to Pattern, one-to-one with filtering in both directions, so pattern, gain-class and correctness slicers filter the benchmark rows; Benchmark Results to Pattern, many-to-one. Hypothesis Results, Analytics Results and Scaling Curves are disconnected and filtered per visual"],
  ["Measures (28)", "06 Benchmarks (22): Variants Timed, Median / Naive / Recommended Runtime (ms), Variant Speed-up, Variants with Different Result, Patterns Tested, Headline Speed-up and its CI Low / High, Median Headline Speed-up, Patterns with Large Gain / No Gain / Correctness Finding, Hypotheses Tested / Supported / Partly Supported / Rejected, Hypothesis Verdict, Scaling Exponent, Scaling Runtime (ms), Result Value. 01 Narrative (3): Headline Executive, Headline Scaling, Headline Pattern. 09 Helpers (3): Colour Verdict, Colour Variant Role, Colour Gain Class. Model total 113 measures"],
  ["Backup", "_backup\phase4_before_20261117\ (model and report definitions) and a zip copy"],
], [18, 82]));
c.push(gap());
c.push(P("**Reconciliation and validation.**", { keepNext: true }));
c.push(B("Row counts, sums and distinct counts of all five tables equal the CSV files; all 17 per-pattern speed-ups and intervals, per-pattern naive and recommended runtimes, the 12 variants with a different result and the hypothesis counts (4 supported, 6 partly supported, 3 rejected) equal the Python outputs."));
c.push(B("The Python DAX validation was extended to the new tables and measures (seven new grains, including the two-way relationship): 113 of 113 measures pass and 84,637 of 84,637 cells match at 32 grains. The first run exposed a naming defect in the Python engine (fixed); the model needed no change."));
c.push(B("The saved TMDL on disk matches the live model: 5 new table files, 113 measures, 16 relationships and the folder parameter."));
c.push(P("**Notes.** The five tables were created by a short script using the Analysis Services library that ships with DAX Studio, because their Power Query definitions were too long to pass through the modelling connection reliably; relationships, column properties and measures used the modelling connection. Executive headline as computed by the model: \"Of 17 SQL patterns, 8 gave a large speed-up (10x or more) and 6 gave none; 7 carry a correctness finding. Hypotheses: 4 supported, 6 partly supported, 3 rejected.\""));

c.push(H2("6.10 Phase 5 as built: leadership report (verified)"));
c.push(P("The report was generated on 17 and 18 November 2026 by one script (_staging\\build_report.js) that writes every page and visual as PBIR JSON from a single page specification. The previous report definition was backed up first. The model was not changed in this phase."));
c.push(T(["Item", "As built"], [
  ["Backup", "_backup\\phase5_before_20261117\\Report_definition\\ and definition.pbir"],
  ["Theme", "CorporateRed.json (source in _staging\\theme\\), registered in the report: red #E60000 header band, dark greys, teal #007C92 for positive values, light grey page background, Segoe UI text, white visual cards with a light border"],
  ["Page standard (1280 x 720)", "Red band with title and business question; page navigator; headline card computed by a measure; KPI card row; three or four core visuals; method note and data as-of card in the footer"],
  ["Pages (10 plus drill-through)", "Executive; Scaling; Index lab (price-threshold slicer); Composite; Rewrites; Subscribers (market slicer); Households (active-window slicer); Prices; Data quality; Glossary (terms, method, decision rules and verdicts). Pattern detail is a hidden drill-through page on Pattern, reached by right-clicking a pattern on the Executive page, with a Back button"],
  ["Visuals", "122 in total: 30 charts and tables, 31 cards, 3 slicers and the page frame (band, titles, navigator, notes). Core visuals: speed-up scorecard, hypothesis register, correctness findings, scaling curves and exponents, engine comparison, selectivity and top-N curves, sargability speed-ups, index-design matrix, stop rate by market, join inflation, active subscriber and household trends, holiday event study, record-price distribution, ZIP concentration"],
  ["Removed", "The original blank page"],
  ["Validation", "Report validator: 0 errors, 0 warnings. Every page loaded in Power BI Desktop and was captured and inspected; no visual errors"],
], [22, 78]));
c.push(gap());
c.push(P("**Review rounds.** Three rounds of screenshots of all 11 pages were inspected. Fixes applied in the generator:", { keepNext: true }));
c.push(B("Automatic chart subtitles removed; titles wrap."));
c.push(B("KPI cards show full values (2,390,793 rather than 2M); chart labels set to sensible decimal places; the index-design matrix shows one decimal."));
c.push(B("Monthly trends use a continuous date axis on the first day of each month, so the whole period fits without scrolling; long category lists are limited to the top N (12 states by ZIP concentration, 5 holidays, 4 states for join inflation)."));
c.push(B("Tables wrap text in fixed-width columns, have no total row, and show the verdict before the statement."));
c.push(B("Shorter tab names in the navigator; the drill-through page no longer appears there."));
c.push(B("Each page's footer describes its own source: benchmark timings, DAX measures, or both."));
c.push(P("**Notes.** The Analytics Results sort key is the result-set number x 100,000 plus the item position; the generator rebuilds that number from the same CSV so that point filters match the model. The Pattern detail page shows blanks when opened directly; it is meant to be reached by drill-through."));

c.push(H2("6.11 Phase 6 as built: master documentation (verified)"));
c.push(P("The master documentation was generated on 18 November 2026 from the project files, so that every dictionary and every number below the narrative can be regenerated after a change."));
c.push(T(["Item", "As built"], [
  ["Deliverables", "_doc\SQL_Performance_Tuning_Master_Documentation.docx and .pdf: 90 pages, 48 figures and 61 tables, with contents, list of figures and list of tables; the PDF has bookmarks from the headings"],
  ["Structure", "Executive summary; 1 Executive overview; 2 Literature and methodology review; 3 Architecture and data model; 4 Report walkthrough (one section per page, with screenshot, how to read it, insight and board interpretation); 5 Python analytics and hypotheses (all 35 notebook figures); 6 Strategic recommendations and playbook; 7 Operations and maintenance; Appendices A to H (measure dictionary with full DAX, column dictionary, partition code, hypothesis register, Python output and data-layer dictionaries, file manifests, glossary, decisions and delivery)"],
  ["Generators (_doc\build)", "tmdl_parse.py parses the saved TMDL into data\model.json; master_content.py collects notebook text, results, manifests and report pages into data\content.json and draws the model and architecture diagrams; build_master.js writes the .docx; finalise_master.ps1 updates every field in Word and exports the PDF"],
  ["Coverage checks", "All 113 measures appear in Appendix A with their DAX; all 175 columns in 19 tables in Appendix B; all 7 exported files in Appendix E; no blank pages, unnumbered captions or broken references in the PDF"],
  ["Report screenshots", "Captured from Power BI Desktop; the drill-through page was captured with a temporary preview filter on pattern 14 and the normal report was restored and validated afterwards"],
], [22, 78]));
c.push(gap());
c.push(P("**Notes.** The drill-through page's headline sentence is truncated for patterns with a long correctness finding (the full text is in the page's right-hand table); this is recorded as a known limitation in the master document."));

c.push(H2("6.12 Phase 7 as built: decision-science walkthrough (verified)"));
c.push(P("The decision-science walkthrough for senior management was generated on 18 November 2026 from the finished solution."));
c.push(T(["Item", "As built"], [
  ["Deliverables", "_doc\SQL_Performance_Tuning_Decision_Science_Report.docx and .pdf: 47 pages, 50 figures, contents and list of figures, PDF bookmarks"],
  ["Structure", "Executive summary with a decision table; 1 Solution overview (problem, goals, hypotheses with their decision meaning, how to use the report as a decision tool); 2 Review (context and practical relevance); 3 Methodology (techniques and the decision each supports, the semantic model, one profile per dataset); 4 Page-by-page walkthrough (decision, full-page screenshot, headline and KPIs, then each core visual shown large with what it shows, decision lens and so-what); 5 Findings and conclusion (measured impact, decision matrix with owner and timing, limits of the evidence)"],
  ["Generators (_doc\build)", "crop_visuals.py cuts each visual from the page captures using its PBIR position; data_profile.py profiles the eight source tables from the offline parquet layers; build_decision.js writes the document; finalise_master.ps1 -Docx updates fields and exports the PDF. Shared styles live in docx_common.js, also used by the master documentation"],
  ["Checks", "No broken references or blank pages; every chart kept on the same page as its explanation; quoted headlines and KPI values match the captured report"],
], [22, 78]));
c.push(gap());

// ---- 7 Roadmap
c.push(H1("7. Roadmap, Standards and Risks"));
c.push(H2("7.1 Phases and gates"));
c.push(P("Each phase ends with a short report and waits for approval. No phase starts early and steps are not merged across phases."));
c.push(T(["Phase", "Goal", "Main deliverables", "Done when"], [
  ["0 Plan (this document)", "Agree scope and method", "This plan; open questions", "Plan approved; questions resolved"],
  ["1 Model foundations", "Governed KPI layer", "Backup; relationships; date table; helper tables; calculated columns; about 80 measures (all but folder 06); measure catalogue; removal list executed", "Every measure returns expected values at several grains; TMDL on disk matches"],
  ["2 DAX validation", "Prove every measure in Python", "_DaxValidation\\ with reference exports, pipeline, engine, notebook, scorecard", "100% of measures covered; zero variance at 1e-9"],
  ["3 Python notebooks", "Run the techniques catalogue", "14 executed notebooks; parquet layers; figures; outputs", "Clean top-to-bottom run; hypotheses decided; figures inspected"],
  ["4 Integration", "Bring results into Power BI", "5 new tables; folder-06 measures; reconciliation", "DAX totals equal Python outputs; TMDL saved"],
  ["5 Leadership report", "Board-level pages", "Theme; 10 pages plus drill-through; schema validation", "All pages load with no visual errors; review passed"],
  ["6 Documentation", "Audit-ready master document", "Master .docx and .pdf with dictionaries parsed from TMDL", "Every measure, column and notebook output documented"],
  ["7 Decision-science report", "Senior-management walkthrough", ".docx and .pdf with screenshots of the model, data and each visual", "Each page tied to a decision and its business impact"],
], [16, 18, 40, 26]));
c.push(H2("7.2 Technical standards"));
c.push(B("**DAX:** measures only in _Measures; numbered display folders; description and format string on each; DIVIDE for ratios; variables over repetition; sort-order columns in Power Query, not DAX."));
c.push(B("**Python:** version 3.12 (Q2); pinned requirements; shared code only in the library; fixed seed; UTF-8 CSV with ISO dates; manifests with row counts and SHA-256."));
c.push(B("**Benchmarks:** protocol in Section 3.3; raw run-level timings are kept so that every reported median can be recomputed."));
c.push(B("**Charts:** colour-blind-safe palette, one value axis, direct labels for up to 4 series, every figure checked for clipping and overlap."));
c.push(B("**Change control:** backup before each phase; model logic changes only after approval; this document updated at each gate."));
c.push(H2("7.3 Risk register"));
c.push(T(["ID", "Risk", "Impact", "Mitigation"], [
  ["R1", "Embedded engines do not behave like SQL Server", "Absolute timings not transferable", "Report ratios, exponents and plan shapes; state the caveat on every benchmark page; two engines bracket the behaviour"],
  ["R2", "Timing noise on a shared laptop", "Unstable verdicts", "Warm-up, 7 repeats, median, bootstrap interval; rerun if interquartile range exceeds 25% of median"],
  ["R3", "Some index features differ (for example WITH TIES, covering includes)", "A pattern cannot be reproduced literally", "Use the closest equivalent and record the adaptation in the notebook, as the reference itself does"],
  ["R4", "Naive queries too heavy at full size (223M-row join; correlated counts on 5.07M rows)", "Long runs or memory failure", "Run at reduced sizes and extrapolate with the fitted curve; label as extrapolated"],
  ["R5", "Accidental refresh of SQL-sourced tables", "Breaks the offline rule; possible data drift", "Never refresh existing tables; refresh new tables individually"],
  ["R6", "Removing ZipCensus columns later needed", "Rework", "Approved removal list; backup; columns can be restored from TMDL"],
  ["R7", "Subscribers.tsv is 316 MB and ZipCensus.tsv 111 MB", "Exceeds repository file limits if committed", "Keep _Data\\raw out of version control (Q11)"],
  ["R8", "Default Python on this machine (3.15) has no data packages", "Notebooks fail to run", "Use the 3.12 installation, which already has the required packages; pin in README"],
  ["R9", "Speed-up thresholds judged too strict or too lenient", "Disputed verdicts", "Thresholds fixed and approved now (Q8); effect sizes always shown next to verdicts"],
], [6, 34, 22, 38]));

// ---- 8 Delivery log
c.push(H1("8. Delivery Log"));
c.push(P("One entry per phase, added at each gate."));
c.push(T(["Date", "Phase", "What was done", "Outcome / decisions"], [
  ["16 November 2026", "0 Plan", "Read the brief and the 17 reference patterns; audited the open Power BI model (tables, columns, relationships, measures, report); profiled all 9 offline files; reconciled offline counts and revenue to the model; drafted this plan.", "Plan v0.1 issued for review. No change made to the model, report or data."],
  ["16 November 2026", "0 Gate", "Plan reviewed.", "Approved with all recommended defaults (Q1 to Q11)."],
  ["16 November 2026", "1 Model foundations", "Backup; manifest regenerated; Calendar marked as date table; 11 relationships; 12 calculated columns; 6 helper and event tables; 85 measures with descriptions and formats; column hygiene; tests at total, year, day, market and state grain with independent SQL cross-checks.", "All measures pass. One DAX defect found and fixed (blank start dates). See Section 6.6."],
  ["16 November 2026", "1 Gate", "Model saved and Auto date/time switched off by the owner; ZipCensus removal list approved; 653 columns removed from the open model; all 85 measures retested.", "Values unchanged. Column removal saved to disk. Phase 1 complete."],
  ["17 November 2026", "2 DAX validation", "Measure catalogue parsed from TMDL; 25 reference grains exported from the model with a checksum manifest; all tables rebuilt from the offline files; 85 measures re-implemented in Python; cell-by-cell reconciliation; notebook executed.", "85 of 85 measures pass; 55,845 of 55,845 cells match; largest difference 0. Two Python engine defects found and fixed; no DAX change. See Section 6.7."],
  ["17 November 2026", "3 Python notebooks", "Shared library and 14 notebooks; two embedded engines loaded from the offline files; 286 query variants timed with result-equivalence checks; 13 hypotheses tested under pre-set rules; exports for Power BI with manifests; independent agent reviews of code, text, exports and figures; final notebooks re-executed from one recorded run.", "All 14 notebooks run without errors or warnings. Verdicts: 4 supported, 6 partly supported, 3 rejected. Seven patterns carry a correctness finding. See Section 6.8. Phase 4 awaited go-ahead."],
  ["17 November 2026", "4 Integration", "Folder parameter; five tables loaded from the notebook CSVs with sort orders built in Power Query; two relationships (one two-way, one-to-one); 28 measures; reconciliation to the Python outputs; Python DAX validation extended to the new measures; model saved and TMDL verified.", "All new aggregates equal the Python outputs; 113 of 113 measures pass validation (84,637 cells). See Section 6.9. Phase 5 awaited go-ahead."],
  ["18 November 2026", "5 Leadership report", "Report backed up; theme registered; 10 pages and one drill-through page generated by script; original blank page removed; validated; loaded in Power BI Desktop; three screenshot review rounds with fixes to layout, number formats, axes and tables.", "122 visuals on 11 pages; 0 validation errors or warnings; every page renders without visual errors. See Section 6.10. Phase 6 awaited go-ahead."],
  ["18 November 2026", "6 Documentation", "Model dictionaries parsed from the saved TMDL; notebook conclusions, hypothesis results and manifests collected from the project files; model and architecture diagrams drawn; report pages captured (drill-through shown for pattern 14); master document generated, fields and lists updated in Word, PDF exported and every page inspected.", "SQL_Performance_Tuning_Master_Documentation .docx and .pdf (90 pages, 48 figures, 61 tables); all 113 measures and 175 columns documented. See Section 6.11. Phase 7 awaited go-ahead."],
  ["18 November 2026", "7 Decision science", "Every report visual cut from the page captures (55 visuals); each source dataset profiled from the offline files with one chart; shared document helpers moved into one module; walkthrough generated, fields updated in Word, PDF exported and every page inspected.", "SQL_Performance_Tuning_Decision_Science_Report .docx and .pdf (47 pages, 50 figures). See Section 6.12. All seven phases delivered."],
], [14, 12, 44, 30]));

// ---- 9 Open questions
c.push(H1("9. Open Questions and Sign-Off"));
c.push(callout("Decision recorded 16 November 2026", "The plan was approved with every recommended default below (Q1 to Q11). The questions are kept for the record."));
c.push(gap());
c.push(T(["#", "Question", "Recommended default", "Why it matters"], [
  ["Q1", "May performance be benchmarked offline with two embedded engines (SQLite and DuckDB) loaded from _Data\\raw, since the database must not be connected?", "Yes", "Without an engine there is nothing to time; this is the core design choice"],
  ["Q2", "Use the Python 3.12 installation (already has pandas, DuckDB, SciPy, statsmodels, matplotlib, Jupyter kernel)?", "Yes; no new installs expected", "The default interpreter (3.15) has none of these"],
  ["Q3", "Reduce ZipCensus from 666 columns to those the patterns use (about 15), after you approve the list?", "Yes, remove from the model (source file untouched)", "Model size and clarity"],
  ["Q4", "Turn off Auto date/time and use Calendar as the single marked date table?", "Yes", "Removes 7 hidden tables; required for consistent time logic"],
  ["Q5", "ZipCounty is in _Data\\raw but not in the model and not used by any pattern. Leave it out?", "Leave out", "Avoids unused assets"],
  ["Q6", "Regenerate _Data\\raw\\_manifest.csv offline for all 9 files (it lists only 2) and leave the extract script unrun?", "Yes", "Integrity baseline for validation"],
  ["Q7", "Fix reference dates as in the source: 1 Oct 2016 for order recency and 31 Dec 2006 for open subscriptions?", "Yes", "Reproducible results"],
  ["Q8", "Accept the benchmark protocol (1 warm-up, 7 runs, median) and the speed-up thresholds in Section 1.5?", "Yes", "Verdict rules must be fixed before analysis"],
  ["Q9", "Report canvas 1280 x 720 (the current blank page is 1920 x 1080)?", "1280 x 720", "Readability on shared screens"],
  ["Q10", "Include DAX twin timings (naive vs optimised measure) as technique T27?", "Yes, priority 2", "Links the SQL lessons to Power BI itself"],
  ["Q11", "Version control: keep the large raw files out of the repository and commit only when you ask?", "Yes; add _Data\\raw\\*.tsv to .gitignore in Phase 1", "Two files exceed common repository size limits"],
], [5, 43, 24, 28]));
c.push(H2("Sign-off checklist"));
c.push(T(["Item", "Status"], [
  ["Scope: 17 code patterns, 5 pillars, 30 techniques", "Approved 16 Nov 2026"],
  ["Hypotheses H1 to H13 and decision rules", "Approved 16 Nov 2026"],
  ["Model changes in Section 6.1 (including removals, subject to a detailed list in Phase 1)", "Approved 16 Nov 2026"],
  ["Report page list in Section 4.2", "Approved 16 Nov 2026"],
  ["Phase order and gates in Section 7.1", "Approved 16 Nov 2026"],
  ["Open questions Q1 to Q11", "Defaults accepted 16 Nov 2026"],
], [70, 30], { size: 18 }));

// ---------- document ----------
const doc = new Document({
  creator: "Solution team", title: "SQL Performance Tuning - Solution Review and Implementation Plan",
  styles: {
    default: { document: { run: { font: FONT, size: 20 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 34, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 25, bold: true, color: DARK }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 21, bold: true, color: TEAL }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 240 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 800, hanging: 240 } } } }] },
    { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 300 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1250, bottom: 1150, left: 1153, right: 1153 } } },
    headers: { default: new Header({ children: [new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: RED, space: 4 } }, children: [run("SQL Performance Tuning  |  Solution Review and Implementation Plan", { size: 16, color: MID })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [run(`Version ${VERSION}  |  ${DATED}  |  Page `, { size: 16, color: MID }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: MID })] })] }) },
    children: c,
  }],
});

const out = path.join(__dirname, "..", "SQL_Performance_Tuning_Solution_Plan.docx");
Packer.toBuffer(doc).then(buf => { fs.writeFileSync(out, buf); console.log("written", out, buf.length); });
