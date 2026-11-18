// Decision-science walkthrough for senior management (Phase 7).
//   py -3.12 -I crop_visuals.py && py -3.12 -I data_profile.py && node build_decision.js
//   -> _doc\SQL_Performance_Tuning_Decision_Science_Report.docx   (then finalise_decision.ps1: fields and PDF)
// Facts come from data\profile.json (dataset profiles), data\visuals.json (cropped report visuals),
// data\model.json (parsed TMDL) and data\content.json (notebook results); the narrative is written here.
"use strict";
const fs = require("fs");
const path = require("path");
const { Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle, TableOfContents, PageBreak, HeadingLevel } = require("docx");
const { RED, DARK, MID, TEAL, WHITE, FONT, W, fmtInt, run, P, H1, H2, H3, B, N, gap, T, TC, callout, FIG, makeDoc } = require("./docx_common");

const VERSION = "1.0";
const DATED = "18 November 2026";
const D = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, "data", f), "utf8"));
const PR = D("profile.json"), VIS = D("visuals.json"), MODEL = D("model.json"), C = D("content.json");
const IMG = path.join(__dirname, "img");
const H = C.hypotheses;
const vc = (v) => H.filter((h) => h.verdict === v).length;
const measures = MODEL.tables.find((t) => t.name === "_Measures").measures;
const folders = [...new Set(measures.map((m) => m.displayFolder))].sort();
const usd = (v) => "$" + Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const c = [];

// ------------------------------------------------------------------ title and front matter
c.push(new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ children: [new TableCell({
  width: { size: W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: RED },
  borders: { top: { style: BorderStyle.NONE, size: 0, color: RED }, bottom: { style: BorderStyle.NONE, size: 0, color: RED }, left: { style: BorderStyle.NONE, size: 0, color: RED }, right: { style: BorderStyle.NONE, size: 0, color: RED } },
  margins: { top: 1100, bottom: 1100, left: 500, right: 500 },
  children: [
    new Paragraph({ spacing: { after: 200 }, children: [run("DECISION-SCIENCE WALKTHROUGH FOR SENIOR MANAGEMENT", { color: WHITE, size: 22, bold: true })] }),
    new Paragraph({ spacing: { after: 240 }, children: [run("SQL Performance Tuning", { color: WHITE, size: 64, bold: true })] }),
    new Paragraph({ children: [run("What the evidence says, which decisions it supports, and how to read every page of the leadership report", { color: WHITE, size: 28 })] }),
  ] })] })] }));
c.push(gap(), gap());
c.push(T(["Item", "Detail"], [
  ["Purpose", "Show senior management how the solution works as a decision tool: the decisions it informs, the evidence behind each, and how to read each report page and visual"],
  ["Version", `${VERSION}, ${DATED}`],
  ["How to read it", "Executive summary and Section 5 for the decisions; Section 4 for the page-by-page walkthrough; Sections 2 and 3 for context, method, the model and the data"],
  ["Companion documents", "SQL_Performance_Tuning_Master_Documentation (full specification and dictionaries); SQL_Performance_Tuning_Solution_Plan (living plan and delivery log)"],
  ["Evidence base", `${fmtInt(C.benchmark.variants)} timed query variants (${fmtInt(C.benchmark.runs)} runs), 13 hypotheses with rules fixed in advance, ${measures.length} DAX measures each proven in Python from the raw files`],
], [22, 78]));
c.push(new Paragraph({ children: [new PageBreak()] }));
c.push(new Paragraph({ spacing: { after: 200 }, children: [run("Contents", { size: 36, bold: true, color: RED })] }));
c.push(new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }));
c.push(new Paragraph({ children: [new PageBreak()] }));
c.push(new Paragraph({ spacing: { after: 200 }, children: [run("List of Figures", { size: 30, bold: true, color: RED })] }));
c.push(new TableOfContents("List of Figures", { hyperlink: true, captionLabelIncludingNumbers: "Figure" }));

// ------------------------------------------------------------------ executive summary
c.push(H1("Executive Summary"));
c.push(P("Most organisations manage query performance by habit. This solution replaces habit with measurement: it tested 17 common SQL practices on our own data, checked that every faster form still gives the same answer, and turned the results into decisions with thresholds attached. The leadership report presents the evidence; this document explains how to use it."));
c.push(callout("The three messages for senior management", [
  "**1. A few practices are worth orders of magnitude; most are not.** Eight of 17 patterns gave a speed-up of 10x or more (up to 12,759x), while six gave none. Effort should go to the few that matter.",
  "**2. Wrong answers are a bigger risk than slow ones.** Seven patterns carry a correctness finding: a rewrite that looks equivalent but changes the number, including a join that inflates counts about 1,157 times and an anti-join that silently returns nothing.",
  "**3. Rules of thumb must be tested on our platform.** Several widely repeated rules (rewrite OR, avoid CTEs, always use window functions) gave no gain here, and the same SQL ran 7x to 82x faster on one engine than the other.",
], RED));
c.push(gap());
c.push(...TC("Decisions this solution informs", ["Decision", "What the evidence says", "Expected impact", "Confidence", "Report page"], [
  ["Which correctness rules go into the query standard first", "Joined counts inflate about 1,157 times; NOT IN with one NULL returns no rows; a 'redundant' join drops 3,424 orders", "Prevents silently wrong KPIs in every joined report", "High (equivalence checks on every pair)", "Executive, Rewrites"],
  ["Where to invest in indexes", "Indexes pay below about 18% selectivity and for ordered retrieval (174x to 1,725x); they cost on every write (3 indexes: load 32x slower)", "Faster lookups and top-N reports; no spend on low-selectivity indexes", "High", "Index lab, Scaling"],
  ["How to build base-count reporting", "A maintained event table answers the 7-day active-subscriber question in 0.45 ms against 5,725 ms (12,759x)", "Near-instant base KPIs on 5 million rows", "High", "Subscribers, Pattern detail"],
  ["Whether to standardise common rewrites", "OR rewrites, CTE vs inline and window carry-forward showed no gain or a loss", "Avoids rework with no benefit", "High for this platform", "Rewrites, Scaling"],
  ["Platform and engine choice for analytics", "Same SQL 7x to 82x faster on the columnar engine; several rewrites help on one engine only", "Re-benchmark before migrating standards", "Moderate (two embedded engines)", "Scaling"],
  ["Data-quality remediation priorities", "3,154 orders with 41 unrecognised state codes; 6,513 with unknown ZIP codes; 3,424 without a customer", "Correct geography and customer KPIs", "High (exact counts)", "Data quality"],
  ["Retention focus by market", "Smallville's stop rate (20.9%) is 13 to 14 points lower than Gotham and Metropolis for the same start cohort", "Learn from the best-retaining market", "Moderate (one cohort)", "Composite"],
  ["Whether to plan campaigns around holidays", "Orders rise after holidays on average (+27%) but the effect is not statistically robust (p = 0.13)", "Avoid spend on an unproven effect", "Low; monitor", "Prices"],
], [20, 30, 20, 14, 16], { size: 15 }));

// ------------------------------------------------------------------ 1 Solution overview
c.push(H1("1. Solution Overview"));
c.push(H2("1.1 The business problem it solves"));
c.push(P("Every report, dashboard and analytical model depends on queries. When those queries are slow, decisions wait and platform costs rise; when they are wrong, decisions are made on bad numbers and nobody notices. The organisation had no evidence base for which query practices matter, so investment in indexes, rewrites and platform changes was guided by opinion."));
c.push(B("**Cost and latency.** One naive query in this data builds 223,242,930 intermediate rows from 192,983 orders before reporting a single number."));
c.push(B("**Trust.** Inflated counts and NULL-unsafe filters return plausible but wrong answers."));
c.push(B("**Prioritisation.** Without measured gains, there is no way to rank engineering work by value."));
c.push(H2("1.2 Goals and objectives"));
c.push(P("**Goal:** turn SQL best-practice claims into measured, decision-ready evidence on our own data, and make that evidence available to leadership in a report they can use without reading SQL."));
[
  "Quantify the gain from each of 17 practices, with an uncertainty interval.",
  "Prove that each faster form returns the same answer before crediting it with any gain.",
  "Find the thresholds that turn evidence into policy: when an index pays, when a rewrite is worth it.",
  "Answer the business questions the queries were written for: active subscribers, active households, price records, holiday demand, stop rates, data quality.",
  "Present everything on one validated Power BI model and report.",
].forEach((t) => c.push(N(t)));
c.push(H2("1.3 Hypotheses"));
c.push(P(`Thirteen hypotheses were written with decision rules before any measurement. ${vc("Supported")} were supported, ${vc("Partly supported")} partly supported and ${vc("Rejected")} rejected. A rejected hypothesis is a finding in its own right: it stops the organisation from investing in a practice that does not pay here.`));
c.push(...TC("Hypotheses and verdicts", ["ID", "Hypothesis", "Verdict", "What it means for decisions"], [
  ...H.map((h) => [h.id, h.statement, `**${h.verdict}**`, {
    H1: "Describe heavy queries by growth class; index ordering columns",
    H2: "Engines matter more than query style; re-test standards per platform",
    H3: "Filter early; never remove a join without testing what it filters",
    H4: "Fund indexes only for selective predicates",
    H5: "Ban functions on indexed columns in code review",
    H6: "Choose composite indexes by testing the workload, not by rule",
    H7: "Do not rewrite OR by habit",
    H8: "Mandate pre-aggregation and reconciliation for joined KPIs",
    H9: "Use NOT EXISTS for safety; speed depends on the engine",
    H10: "Keep maintained event tables; the event query alone is not enough",
    H11: "Use window rewrites for record detection, not for carry-forward",
    H12: "Investigate Smallville's retention",
    H13: "Do not plan on a holiday uplift yet",
  }[h.id]]),
], [5, 40, 15, 40], { size: 15 }));
c.push(H2("1.4 How to use the solution as a decision tool"));
c.push(P("Each page of the report follows the same decision loop, so a reader can move from a question to an action without reading SQL:"));
[
  "**Question.** The red header states the business question the page answers.",
  "**Headline.** A sentence computed from the data states the answer in one line.",
  "**Evidence.** KPI cards and three or four visuals show the measurement; grey is the naive form, teal the recommended form.",
  "**Threshold.** Gain classes (large 10x or more, material 2x to 10x, small 1.2x to 2x, none) and the decision rules turn a number into a verdict.",
  "**Action.** The recommendation and the playbook in Section 5 name the action and the owner.",
].forEach((t) => c.push(N(t, "numbers2")));

// ------------------------------------------------------------------ 2 Review
c.push(H1("2. Review: Context and Practical Relevance"));
c.push(H2("2.1 Why query performance is a management issue"));
c.push(P("Query cost is often treated as a technical detail. In practice it determines how quickly the organisation can answer a question, how much the data platform costs to run, and whether the numbers in front of leadership can be trusted. Three facts from the wider literature on database performance frame this solution:"));
c.push(B("**Growth class matters more than today's runtime.** A query that reads every row grows with the data; one that uses an index barely grows. A query that is acceptable today can be ten times slower at ten times the volume."));
c.push(B("**Indexes are an investment with a running cost.** They speed up selective reads but slow every write and consume storage; they stop paying once a filter keeps a large share of rows."));
c.push(B("**Equivalence is not guaranteed.** Two queries that look equivalent can differ on NULLs, duplicates and missing matches; correctness has to be tested on the actual data."));
c.push(H2("2.2 The reference material"));
c.push(P("The solution is built on 17 code patterns from a practitioner reference on using SQL effectively. Each pattern pairs a business question (for example, how many subscribers are active each day) with a naive and an improved way to write the query. The reference argues that performance tuning is data analysis: alternatives should be measured, not assumed. This solution takes that argument literally and measures every pattern on the organisation's own data."));
c.push(H2("2.3 Practical relevance to this organisation"));
c.push(...TC("Where the patterns touch the business", ["Business area", "Patterns", "Questions answered"], [
  ["Commercial reporting (orders, revenue, prices)", "1, 3 to 6, 8, 16, 17", "How fast can we answer top-N and recency questions? How often do prices reach new highs? Do holidays move demand?"],
  ["Customer base (households)", "15", "How many households are active on a rolling year, and how is that changing?"],
  ["Subscriber base", "7, 14", "How many subscribers are active each day? Do stop rates differ by market?"],
  ["Geography and reference data", "9 to 13", "Which order states are not valid? How concentrated is population? How do joins distort counts?"],
  ["Platform and engineering standards", "All 17", "Which practices to standardise, which indexes to fund, which rewrites to skip"],
], [26, 16, 58]));
c.push(callout("Relevance to Power BI itself", "Power BI's engine is columnar, like the second engine in this study. The same principles apply to DAX and Power Query: filter early, avoid multiplying rows through relationships, prefer set-based logic to row-by-row lookups, and keep column cardinality low."));

// ------------------------------------------------------------------ 3 Methodology
c.push(H1("3. Methodology"));
c.push(H2("3.1 Analysis techniques applied"));
c.push(...TC("Techniques and the decision each supports", ["Technique", "What it does", "Decision it supports"], [
  ["Controlled benchmark (1 warm-up, 7 timed runs, median)", "Times each query form under identical conditions on two engines", "Which practice to adopt"],
  ["Result-equivalence check", "Confirms two forms return the same rows (count and checksum) before comparing speed", "Which rewrites are safe"],
  ["Bootstrap 95% interval", "Puts an uncertainty band on every speed-up; gain class uses the lower end", "How confident to be"],
  ["Scaling regression (log-log)", "Measures how runtime grows with table size", "Capacity planning"],
  ["Selectivity ladder and break-even", "Finds the share of rows at which an index stops paying", "Index investment policy"],
  ["Query-plan capture", "Shows whether the engine seeks or scans, and why", "Code-review rules"],
  ["Proportion test with Holm adjustment", "Compares stop rates between markets with confidence intervals", "Retention focus"],
  ["Event study with permutation test", "Measures orders after national holidays against a weekday baseline", "Campaign timing"],
  ["Concentration analysis (Lorenz curve)", "Shows how population is spread across ZIP codes", "Geographic targeting"],
  ["DAX re-implementation in Python", "Recomputes every report measure from the raw files", "Trust in every number on the report"],
], [30, 42, 28]));
c.push(H2("3.2 From evidence to decision"));
c.push(B("**Rules fixed in advance.** Each hypothesis had a decision rule before measurement; verdicts were computed in code, so they cannot be argued after the fact."));
c.push(B("**Correctness before speed.** A faster form that changes the answer is reported as a correctness finding, never as a gain."));
c.push(B("**Effect size, not significance.** With thousands of rows almost any difference is 'significant'; decisions use practical thresholds (gain classes, 18% break-even, 2-point stop-rate gap)."));
c.push(B("**Independent proof.** Every report number was computed three ways (SQL, Python, DAX) and every DAX measure matches Python to 1e-9."));
c.push(B("**Stated limits.** Timings come from embedded engines on one machine; ratios, growth rates and correctness findings transfer, absolute milliseconds do not."));

c.push(H2("3.3 The semantic model"));
c.push(P(`The Power BI model holds the source data, the helper tables and the Python results in one place, so every page of the report draws on the same governed numbers. It has ${MODEL.tables.length} tables, ${MODEL.relationships.length} relationships and ${measures.length} measures.`));
c.push(...FIG(path.join(IMG, "model_diagram.png"), "Semantic model: tables (by origin) and relationships"));
c.push(P("**How to read the model.**", { keepNext: true }));
c.push(B("**Grey tables** are the source data, imported once from the offline extracts: Orders and OrderLines (commerce), Customers, Products and Campaigns (who and what), Subscribers (subscription base), Calendar (the single date table) and ZipCensus (geography)."));
c.push(B("**Teal tables** are calculated in the model: two event tables (household activity and product price history) that make window-style questions fast, two what-if parameters (price threshold and activity window), the 17-row Pattern table, and the _Measures table that holds every measure."));
c.push(B("**Red tables** are the Python results: one row per timed variant, per pattern, per hypothesis, per plotted point and per scaling point. Pattern Summary filters Pattern in both directions, so selecting a gain class or a correctness finding filters the benchmark rows too."));
c.push(B("**Dashed lines** are inactive relationships (ship date, bill date, stop date, exit date) that individual measures switch on when they need them."));
c.push(...TC("Measures by purpose", ["Folder", "Measures", "Purpose"], folders.map((f) => [f, String(measures.filter((m) => m.displayFolder === f).length), {
  "00 Base": "Counts and totals every page builds on (orders, revenue, lines, units, customers, population)",
  "01 Narrative": "The headline sentence on each page and the data as-of label",
  "02 Scaling and Hygiene": "Price extremes, free lines, recent orders, join effects (patterns 1 to 3)",
  "03 Index and Selectivity": "Selectivity, threshold counts, top-N, stop rates and price averages (patterns 4 to 8)",
  "04 Rewrites and Data Quality": "OR results, unrecognised states, inflation, absence tests (patterns 9 to 12)",
  "05 Windows and Events": "Population shares, active subscribers and households, record prices, holidays (patterns 13 to 17)",
  "06 Benchmarks": "Runtimes, speed-ups, intervals, gain and verdict counts from the Python results",
  "09 Helpers": "Selected parameter values, reference date and colour rules",
}[f] || ""]), [24, 10, 66]));

c.push(H2("3.4 About the data"));
c.push(P("All analysis used offline extracts of eight source tables; the source database was never connected. The extracts were checked against a manifest (rows, bytes, SHA-256) and every total reconciles to the Power BI model. Each dataset is summarised below with what it holds, what it is used for, and what to watch."));
const DS = [
  { n: "Orders", img: "orders", grain: "One row per order", facts: [
    ["Rows", fmtInt(PR.Orders.rows)], ["Period", `${PR.Orders.first} to ${PR.Orders.last}`], ["Revenue", usd(PR.Orders.revenue)],
    ["Average order value", usd(PR.Orders.aov)], ["Distinct state codes / ZIP codes", `${PR.Orders.states} / ${fmtInt(PR.Orders.zips)}`]],
    use: "The centre of the commercial model: revenue, recency, active households, holiday effects, OR rewrites and join-inflation tests.",
    watch: "92 distinct state codes against 51 valid ones (41 unrecognised, 3,154 orders); 3,424 orders whose customer is missing; payment type '??' on 313 orders." },
  { n: "OrderLines", img: "orderlines", grain: "One row per product on an order", facts: [
    ["Rows", fmtInt(PR.OrderLines.rows)], ["Ship dates", `${PR.OrderLines.first} to ${PR.OrderLines.last}`], ["Products ordered", fmtInt(PR.OrderLines.products)],
    ["Units", fmtInt(PR.OrderLines.units)], ["Free lines (total price 0)", `${fmtInt(PR.OrderLines.free)} (${(100 * PR.OrderLines.free / PR.OrderLines.rows).toFixed(1)}%)`]],
    use: "The table for index, selectivity, top-N, composite-index and record-price tests; line revenue reconciles exactly to order revenue.",
    watch: "One price value (zero) holds 15.7% of lines, which is why an index on price helps little for that value." },
  { n: "Customers", img: "customers", grain: "One row per customer", facts: [
    ["Rows", fmtInt(PR.Customers.rows)], ["Households", fmtInt(PR.Customers.households)], ["Households with more than one customer", fmtInt(PR.Customers.multi_households)]],
    use: "Links orders to households for the rolling active-household measures (pattern 15) and tests whether a join to customers is really unnecessary (pattern 3).",
    watch: "Gender is often empty; it is not used in any decision. Some orders reference customers that do not exist here." },
  { n: "Products", img: "products", grain: "One row per product", facts: [
    ["Rows", fmtInt(PR.Products.rows)], ["Product groups", String(PR.Products.groups)], ["In stock", fmtInt(PR.Products.in_stock)], ["Median full price", usd(PR.Products.median_price)]],
    use: "Product groups drive the calendar and book price comparison (pattern 8) and the top-product absence tests (pattern 12).",
    watch: "ARTWORK dominates the catalogue (3,300 of 4,040); one product carries the placeholder group '#N/A'." },
  { n: "Campaigns", img: "campaigns", grain: "One row per marketing campaign", facts: [
    ["Rows", fmtInt(PR.Campaigns.rows)], ["Channels", String(PR.Campaigns.channels)]],
    use: "Reference table related to Orders; available for campaign analysis but not central to any of the 17 patterns.",
    watch: "Small and stable; no quality issues affect the report." },
  { n: "Subscribers", img: "subscribers", grain: "One row per subscription", facts: [
    ["Rows", fmtInt(PR.Subscribers.rows)], ["Start dates", `${PR.Subscribers.first} to ${PR.Subscribers.last}`], ["Stopped", fmtInt(PR.Subscribers.stopped)],
    ["Markets / rate plans", `${PR.Subscribers.markets} / ${PR.Subscribers.rate_plans}`], ["Missing start date", fmtInt(PR.Subscribers.no_start)]],
    use: "The largest table (5.07 million rows): daily active base, starts and stops, the event-table test (pattern 14) and stop rates by market (pattern 7).",
    watch: "181 subscriptions have no start date and one stops before it starts; they are excluded from the active base and reported as a data-quality item." },
  { n: "Calendar", img: "calendar", grain: "One row per day", facts: [
    ["Rows", fmtInt(PR.Calendar.rows)], ["Range", `${PR.Calendar.first} to ${PR.Calendar.last}`], ["Holiday days", fmtInt(PR.Calendar.holiday_days)]],
    use: "The single date table for every time-based measure, and the holiday attributes behind the most-recent-holiday and event-study analyses.",
    watch: "Covers far more years than the data; measures guard against dates beyond the last order." },
  { n: "ZipCensus", img: "zipcensus", grain: "One row per census ZIP code area", facts: [
    ["Rows", fmtInt(PR.ZipCensus.rows)], ["States (including DC)", String(PR.ZipCensus.states)], ["Population", fmtInt(PR.ZipCensus.population)],
    ["Households", fmtInt(PR.ZipCensus.households)], ["Median household income (median ZIP)", usd(PR.ZipCensus.median_zip_income)]],
    use: "Validates order geography (anti-joins), drives the join-inflation example and the population-concentration analysis.",
    watch: "Reduced from 666 to 13 columns in the model; the census is a single snapshot." },
];
DS.forEach((d) => {
  c.push(H3(`${d.n}: ${d.grain.toLowerCase()}`));
  c.push(T(["Fact", "Value"], d.facts, [45, 55], { size: 15 }));
  c.push(...FIG(path.join(IMG, "data", d.img + ".png"), `${d.n}: profile`, 520, 230));
  c.push(P(`**Used for.** ${d.use}`));
  c.push(P(`**Watch.** ${d.watch}`));
});
c.push(H3("Python result tables"));
c.push(P("Five tables return the notebook results to the model: Benchmark Results (286 timed variants), Pattern Summary (17 patterns with speed-up, interval, gain class, verdicts and recommendation), Hypothesis Results (13), Analytics Results (1,429 plotted points in 39 result sets) and Scaling Curves (30). They are loaded from CSV files through one folder parameter and reconcile exactly to the Python outputs."));

// ------------------------------------------------------------------ 4 Analysis & insights
c.push(H1("4. Analysis and Insights: Page-by-Page Walkthrough"));
c.push(P("Each page section opens with the decision the page informs and a screenshot of the full page, then shows each core visual large with what it shows, the decision lens to apply, and the so-what. Headline sentences and KPI values are quoted from the report as captured on 18 November 2026."));
const V = (file) => VIS.find((v) => v.file === file);
function visual(file, shows, lens, sowhat) {
  const v = V(file);
  const out = [];  // the chart carries its own title; the caption names it for the list of figures
  // keep = true: chart, caption, explanation and "So what" box move to a new page together
  out.push(...FIG(path.join(IMG, "visuals", file), v.title || file, v.w >= 700 ? 600 : v.w >= 560 ? 560 : 480, 520, true));
  // keep the explanation with its "So what" box so the box is never stranded alone on a page
  out.push(P(`**What it shows.** ${shows}`, { keepNext: true }));
  out.push(P(`**Decision lens.** ${lens}`, { keepNext: true }));
  out.push(callout("So what", sowhat));
  out.push(gap());
  return out;
}
function page(slug, title, decision, headline, kpis) {
  // each report page starts on a new page so its decision box sits with its screenshot
  const out = [new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun({ text: title, font: FONT })] })];
  out.push(callout("Decision this page informs", decision, RED));
  out.push(...FIG(path.join(IMG, "report", slug + ".png"), `Report page: ${title}`));
  out.push(P(`**Headline.** "${headline}"`, { keepNext: true }));
  if (kpis) out.push(T(kpis.map((k) => k[0]), [kpis.map((k) => `**${k[1]}**`)], kpis.map(() => 1), { size: 15, headFill: DARK }), gap());
  return out;
}
let pn = 0;
const sec = (t) => `4.${++pn} ${t}`;

c.push(...page("executive", sec("Executive summary"), "Which practices to standardise first, and which correctness risks to close.",
  "Of 17 SQL patterns, 8 gave a large speed-up (10x or more) and 6 gave none; 7 carry a correctness finding. Hypotheses: 4 supported, 6 partly supported, 3 rejected.",
  [["Patterns tested", "17"], ["Large gain", "8"], ["No gain", "6"], ["Correctness finding", "7"], ["Hypotheses supported", "4"], ["Rejected", "3"]]));
c.push(...visual("executive_03.png", "Every pattern ranked by how much faster the recommended form ran than the naive form, on a log scale. The top bars run 1,700 to 12,800 times faster; the bottom six are at or below 1x.",
  "Rank investment by the size of the gain, but read the bar together with the correctness table: a large bar with a correctness finding needs a rule, not just a rewrite.",
  "Concentrate effort on the top five practices (event tables, pre-aggregation, ordered indexes, the join-free count, composite indexes). They deliver almost all of the measurable benefit."));
c.push(...visual("executive_04.png", "The register of 13 hypotheses with the verdict computed under the rule written before measurement.",
  "Treat 'Rejected' as a decision: it removes a practice from the investment list. 'Partly supported' means the practice works on one engine or for one sub-case only.",
  "Three popular beliefs (column order rules for composite indexes, OR rewrites, event queries as printed) should not be adopted as standards on this platform."));
c.push(...visual("executive_05.png", "The patterns where a supposedly equivalent or faster form returns a different answer, with the finding in plain words.",
  "Every row is a reporting risk: a KPI built the 'fast' way would be wrong without anyone noticing.",
  "Make these findings the first rules in the query standard and add reconciliation checks to every joined KPI."));

c.push(...page("scaling", sec("Scaling and engines"), "How to plan capacity as data grows, and whether query standards carry across platforms.",
  "At 3,000,000 rows a full scan for MAX takes 240 ms and an index lookup 0.14 ms (1,725 times faster); scan cost grows with exponent 0.99 (1 = linear).",
  [["Variants timed", "286"], ["Median runtime", "44.63 ms"], ["Median headline speed-up", "11.0x"], ["Variants with different result", "12"]]));
c.push(...visual("scaling_03.png", "Median runtime of five access paths as the table grows from 10,000 to 3 million rows (both axes logarithmic). Rising straight lines grow with the data; flat lines do not.",
  "The slope, not the height, is what matters for planning: a query on a rising line will get slower every year the data grows.",
  "Give 'latest', 'largest' and top-N questions an index on the ordering column; their cost stays flat while a scan's grows linearly."));
c.push(...visual("scaling_04.png", "The fitted growth exponent for each access path: about 1 for scans and sorts, about 0 for index and first-row lookups.",
  "Use the exponent to classify reports: anything near 1 on a growing table needs attention before it becomes a problem.",
  "Describe heavy queries by growth class in capacity reviews, not by today's runtime."));
c.push(...visual("scaling_05.png", "The same four aggregation queries on a row store and a columnar engine (log scale).",
  "The engine choice moved runtime by 7x to 82x, more than most query rewrites.",
  "Before adopting a query standard on a new platform, re-run the benchmark there; do not carry folklore across engines."));

c.push(...page("index_lab", sec("Index lab"), "Which indexes to fund, and which coding habits silently disable them.",
  "A price of $0 matches 44,852 of 286,017 order lines (15.7%); the lower this share, the more an index seek saves.",
  [["Lines at price threshold", "44,852"], ["Price selectivity", "15.68%"], ["Free lines", "44,852"], ["Distinct line prices", "4,082"]]));
c.push(...visual("index_lab_04.png", "Runtime of an index seek against a full table scan as the share of matching rows rises from almost none to all rows.",
  "Where the teal line is below the grey, the index pays; the lines cross at about 18% of rows. Above that, the index is slower than reading the table.",
  "Fund indexes for filters that keep a small share of rows; refuse indexes on low-selectivity columns. Use the price-threshold slicer to test a specific value."));
c.push(...visual("index_lab_05.png", "Top-N by price: walking an index against scanning and sorting, as N grows.",
  "For small N the index answers almost instantly; the advantage shrinks as N approaches the whole table.",
  "Ranking and 'top 10' reports are the best use of an ordered index."));
c.push(...visual("index_lab_06.png", "How much faster each query ran when the indexed column was left bare instead of wrapped in a function, arithmetic or a type conversion.",
  "Wrapping a date in a function cost 245x; even simple arithmetic cost 12x.",
  "Make 'no functions on indexed columns' a code-review rule; it is free to fix and among the largest gains measured."));

c.push(...page("composite", sec("Composite indexes and joins"), "How to design multi-column indexes, and where to focus retention effort.",
  "07 Composite indexes on one table: recommended form 348.5x the speed of the naive form (95% interval 276.2 to 708.7). No correctness finding.",
  [["Subscriber starts (26 Dec 2005)", "4,056"], ["Cohort stops", "1,318"], ["Stop rate", "32.50%"], ["CI lower", "31.05%"], ["CI upper", "33.94%"]]));
c.push(...visual("composite_03.png", "Median milliseconds for seven queries under four index designs; lower is better.",
  "No single design wins every query. The equality-first composite (TotalPrice, NumUnits) is best for four, the single-column index for grouping by price, and range-with-group-or-sort queries prefer NumUnits first.",
  "Design composite indexes from the real workload and test the candidates; do not rely on column-order rules of thumb (H6 rejected)."));
c.push(...visual("composite_04.png", "Stop rate by market for everyone who started on 26 December 2005, with the cohort's overall interval on the cards above.",
  "Smallville's 20.9% is 13 to 14 points lower than Gotham (35.2%) and Metropolis (34.0%); the gaps are statistically clear after adjustment, while Gotham and Metropolis do not differ.",
  "Investigate what Smallville does differently (plan mix, channel, tenure) on further cohorts before acting; one start date is one cohort."));
c.push(...visual("composite_05.png", "Average unit price of calendars and books under $100 by month, 2015 to 2016.",
  "Prices move within a narrow band with occasional spikes; the two groups do not move together.",
  "A pricing view the three-table join makes possible; the value of indexing it is small (1.4x), so it is a reporting rather than an engineering priority."));

c.push(...page("rewrites", sec("Rewrite lab"), "Which query rewrites to mandate, which to skip, and which change the answer.",
  "Joining before aggregating turns 192,983 orders into 223,242,930 rows (1,157 times); pre-aggregation avoids it.",
  [["Join inflation factor", "1,156.8"], ["Unrecognised states", "41"], ["States without top product", "21"], ["Holiday ship-or-bill lines", "8,813"], ["Variants with different result", "12"]]));
c.push(...visual("rewrites_03.png", "Naive, recommended and alternative forms for the OR, anti-join, inflation and absence patterns (log scale).",
  "Most pairs sit close together: rewriting OR or switching anti-join syntax changed little. The exception is the per-state join, where the naive form is far slower.",
  "Skip OR rewrites unless a plan shows a scan; spend the effort on pre-aggregation instead."));
c.push(...visual("rewrites_04.png", "For the four largest states, the true number of orders against the number of rows produced by joining orders to ZIP codes on state (log scale).",
  "The join multiplies every order by the number of ZIP codes in its state: thousands of times for large states. Any count taken after this join is wrong.",
  "Require aggregation to the join grain before joining, and a reconciliation of every joined count to its base table."));
c.push(...visual("rewrites_05.png", "For each of the ten most popular products, the number of states where nobody ordered it.",
  "Even the most popular product is missing from 21 states; absence varies widely by product.",
  "A distribution-gap list for commercial teams, and a reminder to define absence questions precisely (the reference's version answered a different question)."));

c.push(...page("subscribers", sec("Subscriber base"), "How to monitor the subscriber base, and what is driving it.",
  "2,390,793 active subscribers at the end of the period; 5,067,854 starts and 2,677,076 stops within it.",
  [["Active subscribers", "2,390,793"], ["Starts", "5,067,854"], ["Stops", "2,677,076"], ["Net change", "2,390,778"]]));
c.push(...visual("subscribers_04.png", "Active subscribers on the first day of each month from 2000 to 2006, counted with the event method.",
  "The base grew steadily to a peak of about 2.75 million early in 2006 and then fell for the rest of the year.",
  "The turn is the signal to watch: track net change monthly and treat a falling base as a retention problem, not an acquisition one."));
c.push(...visual("subscribers_05.png", "Starts and stops by year.",
  "Starts grew every year to 2005; in 2006 stops exceeded starts for the first time.",
  "Retention, not acquisition, became the growth lever in 2006."));
c.push(...visual("subscribers_06.png", "Active subscribers by market at the end of the data.",
  "Gotham holds the largest base (1.0 million), then Metropolis (0.77 million) and Smallville (0.61 million).",
  "Combined with the stop-rate page, Smallville is the smallest market but retains best: a candidate for practices worth copying."));

c.push(...page("households", sec("Household activity"), "How to measure the health of the customer base.",
  "25,461 households ordered in the 365 days to the end of the period, out of 156,258 known households.",
  [["Active households", "25,461"], ["Ordering households", "156,258"], ["Household entries", "167,519"], ["Household exits", "167,519"]]));
c.push(...visual("households_04.png", "Households with an order in the 365 days to the first day of each month, 2010 to 2016. The window length can be changed with the slicer.",
  "Activity rose to about 28,000 in 2011, fell back, then peaked near 40,000 in 2015 before falling to about 25,000.",
  "Use rolling activity, not order volume, as the customer-base health measure; the 2015 peak and decline deserve a re-engagement review."));
c.push(...visual("households_05.png", "Households entering and leaving the active base each year (365-day window).",
  "From 2015 exits exceed entries, which explains the decline in the active base. Over the whole history entries equal exits, because every household eventually lapses in the data.",
  "Target the households that lapsed after 2015; entries alone will not restore the base."));
c.push(...visual("households_06.png", "Orders by year.",
  "Order volume peaked in 2014 and fell afterwards (2016 is a part year).",
  "Read order volume alongside active households: fewer active households is the leading indicator."));

c.push(...page("prices", sec("Prices and holidays"), "Whether to plan around holiday demand, and how to monitor price changes.",
  "1,983 price increases to a new high across 4,040 products; orders arrive on average 24.3 days after a national holiday.",
  [["Record price days", "6,023"], ["Price increase days", "1,983"], ["Products with price history", "4,040"], ["Average days since holiday", "24.3"], ["Orders per day", "75.9"]]));
c.push(...visual("prices_03.png", "Orders on each day after a national holiday, relative to the average for the same weekday and year (1 = average).",
  "Days 2 to 12 after a holiday mostly run 20% to 35% above average, but the permutation test does not rule out chance (p = 0.13) and a regression cross-check gives +4.5% with an interval that includes zero.",
  "Do not commit campaign spend to a post-holiday uplift yet; keep monitoring as more years accumulate."));
c.push(...visual("prices_04.png", "Products by the number of days on which they set a new maximum price (first ship date included).",
  "Most products set a record once or twice; very few reprice upward often.",
  "Use record-price days as a price-change control: products with frequent new highs deserve a pricing review."));
c.push(...visual("prices_05.png", "2015 orders by the national holiday that most recently preceded them (top five).",
  "President's Day and Thanksgiving periods carry the most orders, partly because of how many days follow each holiday before the next.",
  "A descriptive view for campaign calendars; it does not by itself show a holiday effect."));

c.push(...page("data_quality", sec("Geography and data quality"), "Which reference-data problems to fix first, and how concentrated the market is.",
  "3,154 orders carry 41 unrecognised state codes; 6,513 have a ZIP code not in the census and 3,424 have no customer record.",
  [["Unrecognised state orders", "3,154"], ["Orders ZIP not in census", "6,513"], ["Orders without customer", "3,424"], ["Top ZIP share of state", "9.80%"], ["Population", "309,122,569"]]));
c.push(...visual("data_quality_03.png", "The twelve states where a single ZIP code holds the largest share of the state's population.",
  "In DC one ZIP code holds 9.8% of residents; in small states a handful of ZIP codes cover much of the population.",
  "For campaigns in these states, ZIP-level targeting reaches a large share of residents with few areas."));
c.push(...visual("data_quality_04.png", "Order state codes that do not exist in the census list, ranked by orders.",
  "The largest group is a blank state code (1,119 orders), followed by Canadian provinces (ON, BC, PQ) and Puerto Rico.",
  "Fix capture at source and decide how to treat non-US orders; every geography-based KPI is affected."));
c.push(...visual("data_quality_05.png", "Cumulative share of population against the share of ZIP codes, from smallest to largest.",
  "Half of all residents live in about 11% of ZIP codes (Gini 0.67).",
  "Geographic effort should follow population, not ZIP code counts."));

c.push(...page("glossary", sec("Glossary and method"), "How to challenge a number: what each term means and how it was produced.",
  "This page has no headline; it explains the terms, the method and the decision rule behind every verdict.", null));
c.push(...visual("glossary_03.png", "The decision rule and computed verdict for each hypothesis.",
  "Every verdict can be traced to a rule written before the measurement.",
  "Use this page in governance reviews when a finding is challenged."));

c.push(...page("pattern_detail", sec("Pattern detail (drill-through)"), "Settling technical disputes: whether a speed-up came with the same answer.",
  "14 Active subscribers by day: recommended form 12,758.9x the speed of the naive form (95% interval 11,459.5 to 15,716.3). Correctness finding: the printed event query subtracts stops of subscribers with no start date; restricted to valid dates it equals the calendar method.",
  [["Headline speed-up", "12,758.9x"], ["CI low", "11,459.5x"], ["CI high", "15,716.3x"], ["Variants timed", "16"], ["Different result", "2"]]));
c.push(...visual("pattern_detail_03.png", "Every variant timed for the selected pattern, with engine, table size, median runtime, whether the result matched, and the plan the engine used. Shown for pattern 14.",
  "Read the Result Match column first: the event query as printed is not faster on the row store and gives a different answer; only the maintained event table is both fast and correct (0.45 ms against 5,725 ms).",
  "The gain comes from keeping a daily event table, not from rewriting the query. That is an engineering decision about pipelines."));
c.push(...visual("pattern_detail_04.png", "The headline comparison, the hypothesis verdict and the recommendation for the selected pattern.",
  "The recommendation is the action to take; the verdict states how strong the evidence is.",
  "Reach this page by right-clicking a pattern on the Executive page and choosing Drill through > Pattern detail."));

// ------------------------------------------------------------------ 5 Findings & conclusion
c.push(H1("5. Findings and Conclusion"));
c.push(H2("5.1 Expected business impact"));
c.push(P("Impact is stated as measured ratios and runtimes from the study. Absolute times come from embedded engines on one machine; the ratios are what transfer."));
c.push(...TC("Measured impact of the main practices", ["Practice", "Before", "After", "Business effect"], [
  ["Maintained event table for the daily subscriber base (7 days, 5.07M rows)", "5,725 ms (calendar method)", "0.45 ms", "Base KPIs that refresh instantly. Illustration: 100 refreshes a day would take about 9.5 minutes of query time before and under 0.1 seconds after"],
  ["Pre-aggregation before joining orders to ZIP codes", "13.7 s on the columnar engine, and wrong without COUNT(DISTINCT)", "4.9 ms", "Correct per-state counts; removes a 223-million-row intermediate result"],
  ["Index on the ordering column (MAX at 3M rows)", "240 ms, growing linearly", "0.14 ms, flat", "Recency and top-N reports that do not slow down as data grows"],
  ["Bare column in predicates (date wrapped in a function)", "Full scan", "Index seek, up to 245x faster", "A zero-cost code-review fix"],
  ["Window function for record-price days", "3,303 ms (correlated)", "126 ms", "Price-change monitoring 26x faster"],
  ["Correctness rules (inflation, NOT IN, dropped rows)", "Counts inflated ~1,157x; empty anti-join; 3,424 orders dropped", "Reconciled counts", "Trustworthy KPIs; avoids decisions on wrong numbers"],
], [28, 22, 18, 32], { size: 15 }));
c.push(H2("5.2 Key strategic decisions"));
c.push(...TC("Decision matrix", ["Decision", "Recommended choice", "Owner", "When", "Measure of success"], [
  ["Query standard", "Adopt the style guide with correctness rules first (reconcile joined counts, NOT EXISTS, test 'redundant' joins, define absence)", "Query standards group", "Now", "Rules cited in code reviews; no inflated KPIs"],
  ["Index investment", "Fund indexes only for selective (<18% of rows), sargable or ordered access; review existing low-selectivity indexes", "Data platform", "1 to 3 months", "Index portfolio with evidence; faster top-N reports; load times stable"],
  ["Reporting pipelines", "Build daily event tables for subscribers and households; point base KPIs at them", "Data engineering", "1 to 3 months", "Base KPIs equal to the calendar method, at a fraction of the cost"],
  ["Platform standards", "Re-run the top eight patterns on the production platform before any migration or standard change", "Data platform", "1 to 3 months", "Ratios confirmed or revised"],
  ["Data quality", "Fix state, ZIP and customer reference data at source; publish exceptions monthly", "Data owners", "Now", "Exception counts on the Data quality page fall"],
  ["Retention", "Study Smallville's lower stop rate on further cohorts and test its practices elsewhere", "Commercial analytics", "3 to 6 months", "Retention drivers identified and piloted"],
  ["Holiday campaigns", "Do not budget for a post-holiday uplift; monitor as data accumulates", "Marketing", "Ongoing", "Effect re-tested annually"],
  ["Customer health KPI", "Use rolling 365-day active households as the headline customer measure", "Commercial analytics", "Now", "Measure on the leadership scorecard"],
], [16, 36, 16, 12, 20], { size: 15 }));
c.push(H2("5.3 Risks and limits of the evidence"));
c.push(B("Timings come from two embedded engines on one machine, not from the production database; repeat the top patterns there before quoting milliseconds."));
c.push(B("The stop-rate comparison covers one start cohort observed for about one year; treat it as a lead to investigate, not a verdict on the markets."));
c.push(B("The holiday effect is not statistically robust; more years of data are needed."));
c.push(B("Subscriber data ends in December 2006 and order data in September 2016; the business answers describe those periods."));
c.push(H2("5.4 Conclusion"));
c.push(P("The solution gives leadership a measured answer to a question that is usually settled by opinion: which query practices are worth the effort. The answer is uneven and actionable. A handful of practices (event tables, pre-aggregation, ordered and sargable indexing) deliver gains of hundreds to thousands of times; several popular rewrites deliver nothing on this platform; and the largest risks are wrong answers, not slow ones. Because every number is validated and every verdict follows a rule fixed in advance, the report can be used directly in investment, standards and data-quality decisions, and re-run whenever the data or the platform changes."));
c.push(callout("Recommended next step", "Approve the query style guide and the reconciliation controls now, and commission the production re-benchmark of the top eight patterns so the index and pipeline investments can be sized on the live platform.", RED));

const doc = makeDoc({ title: "SQL Performance Tuning: Decision-Science Walkthrough", header: "SQL Performance Tuning  |  Decision-Science Walkthrough", version: VERSION, dated: DATED, children: c });
const out = path.join(__dirname, "..", "SQL_Performance_Tuning_Decision_Science_Report.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("written", out, buf.length); });
