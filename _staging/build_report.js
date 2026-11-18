// Generates the leadership report (PBIR) for PBIReport.Report from one page specification.
//   node _staging/build_report.js            -> rewrites PBIReport.Report/definition/pages, theme and report.json registration
// Page and visual names are derived from stable hashes, so regenerating overwrites the same files.
"use strict";
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const ROOT = path.resolve(__dirname, "..");
const REPORT = path.join(ROOT, "PBIReport.Report");
const DEF = path.join(REPORT, "definition");
const PAGES = path.join(DEF, "pages");
const THEME_SRC = path.join(__dirname, "theme", "CorporateRed.json");
const SCHEMA = {
  page: "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
  visual: "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json",
};
const W = 1280, H = 720;
const C = { red: "#E60000", dark: "#25282B", grey: "#4A4D4E", mid: "#7F8182", light: "#B0B2B3", teal: "#007C92", white: "#FFFFFF" };
const M = "_Measures";

// ------------------------------------------------------------------ encoding helpers
const hex = (s, n) => crypto.createHash("sha1").update(s).digest("hex").slice(0, n);
const L = (v) => ({ expr: { Literal: { Value: v } } });
const str = (s) => L("'" + String(s).replace(/'/g, "''") + "'");
const num = (n) => L(`${n}D`);
const int = (n) => L(`${n}L`);
const bool = (b) => L(b ? "true" : "false");
const colour = (h) => ({ solid: { color: str(h) } });
const lit = (v) => (typeof v === "number" ? (Number.isInteger(v) ? `${v}L` : `${v}D`) : v instanceof Date ? `datetime'${v.toISOString().slice(0, 19)}'` : "'" + String(v).replace(/'/g, "''") + "'");

const colRef = (t, c) => ({ Column: { Expression: { SourceRef: { Entity: t } }, Property: c } });
const measRef = (m, t = M) => ({ Measure: { Expression: { SourceRef: { Entity: t } }, Property: m } });
function proj(f) {
  const isM = typeof f === "string" || f.m;
  if (isM) {
    const m = typeof f === "string" ? f : f.m;
    return { field: measRef(m), queryRef: `${M}.${m}`, nativeQueryRef: f.label || m };
  }
  return { field: colRef(f.t, f.c), queryRef: `${f.t}.${f.c}`, nativeQueryRef: f.label || f.c };
}
const role = (fields) => ({ projections: fields.map(proj) });

let filterCounter = 0;
function filterBase(t, c, seed) {
  return { name: "Filter" + hex(seed + "|" + (filterCounter++), 24), field: colRef(t, c) };
}
function catFilter(t, c, values, seed, hidden = true) {
  const f = filterBase(t, c, seed);
  return Object.assign(f, {
    type: "Categorical",
    filter: { Version: 2, From: [{ Name: "f", Entity: t, Type: 0 }],
      Where: [{ Condition: { In: { Expressions: [{ Column: { Expression: { SourceRef: { Source: "f" } }, Property: c } }],
        Values: values.map((v) => [{ Literal: { Value: lit(v) } }]) } } }] },
    howCreated: "User", isHiddenInViewMode: hidden,
  });
}
function rangeFilter(t, c, lo, hi, seed, hidden = true) {
  const f = filterBase(t, c, seed);
  return Object.assign(f, {
    type: "Advanced",
    filter: { Version: 2, From: [{ Name: "f", Entity: t, Type: 0 }],
      Where: [{ Condition: { Between: { Expression: { Column: { Expression: { SourceRef: { Source: "f" } }, Property: c } },
        LowerBound: { Literal: { Value: lit(lo) } }, UpperBound: { Literal: { Value: lit(hi) } } } } }] },
    howCreated: "User", isHiddenInViewMode: hidden,
  });
}

// Top N values of a column by a measure (visual-level, hidden)
function topN(t, c, measure, n, seed) {
  const f = filterBase(t, c, seed);
  return Object.assign(f, {
    type: "TopN",
    filter: { Version: 2,
      From: [{ Name: "subquery", Type: 2, Expression: { Subquery: { Query: { Version: 2,
        From: [{ Name: "s", Entity: t, Type: 0 }, { Name: "m", Entity: M, Type: 0 }],
        Select: [{ Column: { Expression: { SourceRef: { Source: "s" } }, Property: c }, Name: "field" }],
        OrderBy: [{ Direction: 2, Expression: { Measure: { Expression: { SourceRef: { Source: "m" } }, Property: measure } } }],
        Top: n } } } },
        { Name: "f", Entity: t, Type: 0 }],
      Where: [{ Condition: { In: { Expressions: [{ Column: { Expression: { SourceRef: { Source: "f" } }, Property: c } }], Table: { SourceRef: { Source: "subquery" } } } } }] },
    howCreated: "User", isHiddenInViewMode: true,
  });
}

// ------------------------------------------------------------------ visual builders
function container(page, key, pos, visual, filters) {
  const name = hex(page.id + "|" + key, 20);
  const v = { $schema: SCHEMA.visual, name, position: Object.assign({ z: pos.z || 1000, tabOrder: pos.z || 1000 }, pos), visual };
  delete v.position.z; v.position = { x: pos.x, y: pos.y, z: pos.z || 1000, height: pos.h, width: pos.w, tabOrder: pos.z || 1000 };
  if (filters && filters.length) v.filterConfig = { filters };
  page.visuals.push(v);
  return v;
}
const noChrome = () => ({
  background: [{ properties: { show: bool(false) } }],
  border: [{ properties: { show: bool(false) } }],
  title: [{ properties: { show: bool(false) } }],
  visualHeader: [{ properties: { show: bool(false) } }],
  padding: [{ properties: { top: num(0), bottom: num(0), left: num(0), right: num(0) } }],
});
function titled(title, extra = {}) {
  return Object.assign({
    title: [{ properties: { show: bool(true), text: str(title), fontSize: num(11), titleWrap: bool(true) } }],
    subTitle: [{ properties: { show: bool(false) } }],
    padding: [{ properties: { top: num(6), bottom: num(6), left: num(10), right: num(10) } }],
  }, extra);
}
function shapeRect(page, key, pos, fill) {
  return container(page, key, pos, {
    visualType: "shape",
    objects: {
      shape: [{ properties: { tileShape: str("rectangle") } }],
      fill: [{ properties: { fillColor: colour(fill), transparency: num(0) }, selector: { id: "default" } }],
      outline: [{ properties: { show: bool(false) }, selector: { id: "default" } }],
    },
    visualContainerObjects: noChrome(),
  });
}
function textbox(page, key, pos, paragraphs, vco) {
  return container(page, key, pos, {
    visualType: "textbox",
    objects: { general: [{ properties: { paragraphs } }] },
    visualContainerObjects: vco || noChrome(),
  });
}
const run = (text, size, colourHex, family = "Segoe UI", weight) => {
  const r = { value: text, textStyle: { fontFamily: family, fontSize: `${size}px`, color: colourHex } };
  if (weight) r.textStyle.fontWeight = weight;
  return r;
};
const para = (runs, align = "left") => ({ textRuns: runs, horizontalTextAlignment: align });

function card(page, key, pos, measures, opts = {}) {
  const valueSize = opts.valueSize || 20, labelSize = opts.labelSize || 10;
  const objects = {
    value: [{ properties: { fontSize: num(valueSize), fontColor: colour(opts.valueColour || C.dark), ...(opts.wrap ? { textWrap: bool(true) } : {}),
      ...(opts.align ? { horizontalAlignment: str(opts.align) } : {}),
      ...(opts.units === false ? {} : { labelDisplayUnits: num(1) }) }, selector: { id: "default" } }],
    label: [{ properties: { show: bool(opts.hideLabel ? false : true), fontSize: num(labelSize), fontColor: colour(C.mid) }, selector: { id: "default" } }],
    padding: [{ properties: { paddingUniform: num(opts.pad == null ? 6 : opts.pad) }, selector: { id: "default" } }],
    layout: [{ properties: { paddingUniform: num(0) }, selector: { id: "default" } }],
  };
  const vco = opts.chrome === false ? noChrome() : {
    title: [{ properties: { show: bool(false) } }],
    padding: [{ properties: { top: num(4), bottom: num(4), left: num(8), right: num(8) } }],
    ...(opts.accent ? { border: [{ properties: { show: bool(true), color: colour(C.teal), width: num(1), radius: num(4) } }] } : {}),
  };
  return container(page, key, pos, {
    visualType: "cardVisual",
    query: { queryState: { Data: role(measures) } },
    objects,
    visualContainerObjects: vco,
  }, opts.filters);
}

function chart(page, key, pos, type, { category, series, y, title, logY, logX, sort, defaultColour, filters, labels, scalarX, legendPos, precision }) {
  const qs = { Category: role([category]), Y: role(y) };
  if (series) qs.Series = role([series]);
  const objects = {};
  objects.valueAxis = [{ properties: { show: bool(true), ...(logY ? { logAxisScale: bool(true) } : {}), showAxisTitle: bool(false), gridlineShow: bool(true) } }];
  objects.categoryAxis = [{ properties: { show: bool(true), showAxisTitle: bool(false), ...(scalarX ? { axisType: str("Scalar") } : {}), ...(logX ? { logAxisScale: bool(true) } : {}) } }];
  if (series || y.length > 1) objects.legend = [{ properties: { show: bool(true), position: str(legendPos || "Top") } }];
  if (defaultColour && !series && y.length === 1) objects.dataPoint = [{ properties: { defaultColor: colour(defaultColour) } }];
  if (labels) objects.labels = [{ properties: { show: bool(true), labelDisplayUnits: num(1), ...(precision != null ? { labelPrecision: int(precision) } : {}) } }];
  const visual = { visualType: type, query: { queryState: qs }, objects, visualContainerObjects: titled(title) };
  if (sort) visual.query.sortDefinition = { sort: [{ field: sort.m ? measRef(sort.m) : colRef(sort.t, sort.c), direction: sort.dir || "Descending" }], isDefaultSort: false };
  return container(page, key, pos, visual, filters);
}

function table(page, key, pos, fields, title, filters, opts = {}) {
  const visual = {
    visualType: "tableEx",
    query: { queryState: { Values: role(fields) } },
    objects: {
      columnHeaders: [{ properties: { columnAdjustment: str("growToFit"), autoSizeColumnWidth: bool(false), fontColor: colour(C.white), backColor: colour(C.grey), wordWrap: bool(true) } }],
      values: [{ properties: { backColorPrimary: colour(C.white), backColorSecondary: colour("#F4F4F4"), fontColorPrimary: colour(C.dark), fontColorSecondary: colour(C.dark),
        wordWrap: bool(true) } }],
      total: [{ properties: { totals: bool(false) } }],
    },
    visualContainerObjects: titled(title, { stylePreset: [{ properties: { name: str("None") } }] }),
  };
  if (opts.sort) visual.query.sortDefinition = { sort: [{ field: opts.sort.m ? measRef(opts.sort.m) : colRef(opts.sort.t, opts.sort.c), direction: opts.sort.dir || "Ascending" }], isDefaultSort: false };
  // fixed column widths (px, in field order) so long text wraps inside the visual instead of scrolling sideways
  if (opts.widths) visual.objects.columnWidth = fields.map((f, i) => ({ properties: { value: num(opts.widths[i]) }, selector: { metadata: proj(f).queryRef } }));
  return container(page, key, pos, visual, filters);
}

function matrix(page, key, pos, rows, columns, values, title, filters) {
  const visual = {
    visualType: "pivotTable",
    query: { queryState: { Rows: role(rows), Columns: role(columns), Values: role(values) } },
    objects: {
      columnHeaders: [{ properties: { columnAdjustment: str("growToFit"), autoSizeColumnWidth: bool(true), fontColor: colour(C.white), backColor: colour(C.grey) } }],
      rowHeaders: [{ properties: { fontColor: colour(C.dark), backColor: colour(C.white) } }],
      values: [{ properties: { backColorPrimary: colour(C.white), backColorSecondary: colour("#F4F4F4"), fontColorPrimary: colour(C.dark), fontColorSecondary: colour(C.dark) } }],
      subTotals: [{ properties: { rowSubtotals: bool(false), columnSubtotals: bool(false) } }],
      columnFormatting: values.map((f) => ({ properties: { labelPrecision: int(1) }, selector: { metadata: proj(f).queryRef } })),
    },
    visualContainerObjects: titled(title, { stylePreset: [{ properties: { name: str("None") } }] }),
  };
  return container(page, key, pos, visual, filters);
}

function slicer(page, key, pos, field, header, mode = "Dropdown") {
  return container(page, key, pos, {
    visualType: "slicer",
    query: { queryState: { Values: role([field]) } },
    objects: {
      data: [{ properties: { mode: str(mode) } }],
      header: [{ properties: { show: bool(true), text: str(header) } }],
    },
    visualContainerObjects: {
      title: [{ properties: { show: bool(false) } }],
      padding: [{ properties: { top: num(6), bottom: num(6), left: num(8), right: num(8) } }],
    },
  });
}

// ------------------------------------------------------------------ page frame
const analytics = (rs, seed) => catFilter("Analytics Results", "Result Set", [rs], seed);
// The model's Item Sort is (result set index) x 100,000 + item_sort, with result sets numbered by (notebook, result_set),
// exactly as in the Analytics Results Power Query; this rebuilds that index from the same CSV.
const RS_INDEX = (() => {
  const text = fs.readFileSync(path.join(ROOT, "_PythonNotebook", "outputs", "analytics_results.csv"), "utf8");
  const rows = [];  // quote-aware CSV parse (item and series labels may contain commas, quotes and line breaks)
  let row = [], field = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; } else field += ch; }
    else if (ch === '"') q = true;
    else if (ch === ",") { row.push(field); field = ""; }
    else if (ch === "\n" || ch === "\r") { if (ch === "\r" && text[i + 1] === "\n") i++; row.push(field); rows.push(row); row = []; field = ""; }
    else field += ch;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  const head = rows[0], iRs = head.indexOf("result_set"), iNb = head.indexOf("notebook");
  const sets = new Map();
  for (const f of rows.slice(1)) if (f.length === head.length) sets.set(f[iRs], Number(f[iNb]));
  const ordered = [...sets.entries()].sort((a, b) => a[1] - b[1] || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  return new Map(ordered.map(([rs], i) => [rs, i + 1]));
})();
const itemSort = (rs, k) => RS_INDEX.get(rs) * 100000 + k;
const AF = { t: "Analytics Results", c: "Item" }, AS = { t: "Analytics Results", c: "Series" }, AV = "Result Value";

function frame(page, title, question, headline, note) {
  shapeRect(page, "band", { x: 0, y: 0, w: W, h: 62, z: 100 }, C.red);
  textbox(page, "title", { x: 20, y: 2, w: 900, h: 34, z: 200 }, [para([run(title, 20, C.white, "Segoe UI Semibold")])]);
  textbox(page, "question", { x: 20, y: 34, w: 1100, h: 26, z: 210 }, [para([run(question, 12, "#FDE2E2")])]);
  container(page, "nav", { x: 0, y: 62, w: W, h: 30, z: 300 }, {
    visualType: "pageNavigator",
    objects: {
      text: [{ properties: { fontSize: num(9), fontColor: colour(C.grey) }, selector: { id: "default" } },
             { properties: { fontColor: colour(C.white), bold: bool(true) }, selector: { id: "selected" } }],
      fill: [{ properties: { show: bool(true), fillColor: colour("#EBEBEB") }, selector: { id: "default" } },
             { properties: { show: bool(true), fillColor: colour(C.grey) }, selector: { id: "selected" } }],
      outline: [{ properties: { show: bool(false) }, selector: { id: "default" } }],
      pages: [{ properties: { showHiddenPages: bool(false) } }],
    },
    visualContainerObjects: noChrome(),
  });
  if (headline) card(page, "headline", { x: 20, y: 98, w: 1240, h: 52, z: 400 }, [headline], { valueSize: 12, hideLabel: true, wrap: true, align: "left", valueColour: C.dark, accent: true, pad: 2, units: false });
  textbox(page, "note", { x: 20, y: 688, w: 880, h: 28, z: 500 }, [para([run(note || NOTE.bench, 9, C.mid)])]);
  card(page, "asof", { x: 910, y: 686, w: 350, h: 30, z: 510 }, ["Data As-Of"], { valueSize: 9, hideLabel: true, chrome: false, align: "right", valueColour: C.mid, pad: 0 });
}
const NOTE = {
  bench: "Method: median of timed runs on two embedded engines (SQLite row store, DuckDB columnar) loaded from the offline extracts; ratios transfer, absolute timings do not.",
  model: "Method: DAX measures on the offline extracts, each re-computed in Python and matched to 1e-9. Slicers filter the cards and charts on this page.",
  mixed: "Method: cards and the market chart are DAX measures on the offline extracts; timing visuals are medians of runs on SQLite and DuckDB.",
};
const KPI = { x: 20, y: 156, h: 76 };
const MAIN = { y: 240, h: 440 };

// ------------------------------------------------------------------ pages
const pages = [];
function newPage(slug, displayName, extra = {}) {
  const p = { id: hex("page|" + slug, 20), slug, displayName, visuals: [], extra };
  pages.push(p);
  return p;
}

// 1 Executive summary
{
  const p = newPage("exec", "Executive");
  frame(p, "Executive summary", "Which SQL practices matter most, and what should we do about them?", "Headline Executive");
  card(p, "kpi", { ...KPI, w: 1240 }, ["Patterns Tested", "Patterns with Large Gain", "Patterns with No Gain", "Patterns with Correctness Finding", "Hypotheses Supported", "Hypotheses Rejected"]);
  chart(p, "scorecard", { x: 20, y: MAIN.y, w: 620, h: MAIN.h }, "clusteredBarChart", {
    category: { t: "Pattern", c: "Pattern" }, y: ["Headline Speed-up"], logY: true, defaultColour: C.teal, labels: true, precision: 1,
    sort: { m: "Headline Speed-up" }, title: "Speed-up of the recommended form by pattern (log scale; below 1 = slower)" });
  table(p, "hyp", { x: 660, y: MAIN.y, w: 600, h: 216 }, [{ t: "Hypothesis Results", c: "Hypothesis" }, { t: "Hypothesis Results", c: "Verdict" }, { t: "Hypothesis Results", c: "Statement" }],
    "Hypothesis register (rules fixed before measurement)", null, { wrap: true, widths: [70, 105, 380], sort: { t: "Hypothesis Results", c: "Hypothesis" } });
  table(p, "findings", { x: 660, y: 464, w: 600, h: 216 }, [{ t: "Pattern", c: "Pattern" }, { t: "Pattern Summary", c: "Correctness Finding" }],
    "Correctness findings: a faster form that changes the answer", [catFilter("Pattern Summary", "Has Correctness Finding", ["Yes"], "exec-find")], { wrap: true, widths: [190, 365] });
}
// 2 Scaling and engines
{
  const p = newPage("scaling", "Scaling");
  frame(p, "Scaling and engines", "How does query cost grow with data, and do engines agree on the same SQL?", "Headline Scaling");
  card(p, "kpi", { ...KPI, w: 1240 }, ["Variants Timed", "Median Runtime (ms)", "Median Headline Speed-up", "Variants with Different Result"]);
  chart(p, "curves", { x: 20, y: MAIN.y, w: 760, h: MAIN.h }, "lineChart", {
    category: { t: "Scaling Curves", c: "Rows in Table" }, series: { t: "Scaling Curves", c: "Access Path" }, y: ["Scaling Runtime (ms)"],
    logY: true, logX: true, scalarX: true, legendPos: "Top", title: "Median runtime by access path as the table grows (ms, log-log)" });
  table(p, "exponents", { x: 800, y: MAIN.y, w: 460, h: 216 }, [{ t: "Scaling Curves", c: "Access Path" }, "Scaling Exponent"],
    "Scaling exponent (1 = linear, 0 = constant)", null, { widths: [300, 130], sort: { m: "Scaling Exponent", dir: "Descending" } });
  chart(p, "engines", { x: 800, y: 464, w: 460, h: 216 }, "clusteredBarChart", {
    category: AF, series: AS, y: [AV], logY: true, filters: [analytics("engine_runtime", "eng")], title: "Same SQL on two engines (median ms, log scale)" });
}
// 3 Index lab
{
  const p = newPage("index", "Index lab");
  frame(p, "Index lab", "When does an index pay off, and when does it stop helping?", "Headline Index Lab");
  card(p, "kpi", { ...KPI, w: 960 }, ["Lines at Price Threshold", "Price Selectivity %", "Free Lines", "Distinct Line Prices"]);
  slicer(p, "threshold", { x: 1000, y: KPI.y, w: 260, h: KPI.h }, { t: "Price Threshold", c: "Price Threshold" }, "Price threshold (USD)");
  chart(p, "ladder", { x: 20, y: MAIN.y, w: 620, h: MAIN.h }, "lineChart", {
    category: AF, series: AS, y: [AV], logY: true, filters: [analytics("selectivity_ladder", "ladder")],
    title: "Seek vs scan as more rows match (median ms, log scale; x = share of rows matched)" });
  chart(p, "topn", { x: 660, y: MAIN.y, w: 600, h: 216 }, "lineChart", {
    category: AF, series: AS, y: [AV], logY: true, filters: [analytics("topn_runtime", "topn")], title: "Top-N by price: index walk vs scan and sort (median ms, log)" });
  chart(p, "sarg", { x: 660, y: 464, w: 600, h: 216 }, "clusteredColumnChart", {
    category: AF, y: [AV], defaultColour: C.teal, labels: true, precision: 1, filters: [analytics("sargability_speedup", "sarg")], title: "Speed-up from leaving the column bare in the predicate (x)" });
}
// 4 Composite indexes and joins
{
  const p = newPage("composite", "Composite");
  frame(p, "Composite indexes and joins", "Which index design fits which query, and do stop rates differ by market?", null, NOTE.mixed);
  card(p, "headline", { x: 20, y: 98, w: 1240, h: 52, z: 400 }, ["Headline Pattern"], { valueSize: 12, hideLabel: true, wrap: true, align: "left", accent: true, pad: 2, units: false,
    filters: [catFilter("Pattern", "Pattern No", [7], "comp-head")] });
  card(p, "kpi", { ...KPI, w: 1240 }, ["Subscriber Starts", "Cohort Stops", "Stop Rate", "Stop Rate CI Lower", "Stop Rate CI Upper"],
    { filters: [catFilter("Calendar", "Date", [new Date(Date.UTC(2005, 11, 26))], "comp-kpi")] });
  matrix(p, "designs", { x: 20, y: MAIN.y, w: 620, h: MAIN.h }, [AF], [AS], [AV], "Median ms: seven queries under four index designs",
    [analytics("index_design_matrix", "matrix")]);
  chart(p, "stoprate", { x: 660, y: MAIN.y, w: 600, h: 216 }, "clusteredBarChart", {
    category: { t: "Subscribers", c: "Market" }, y: ["Stop Rate"], defaultColour: C.teal, labels: true,
    filters: [catFilter("Calendar", "Date", [new Date(Date.UTC(2005, 11, 26))], "comp-stop")], title: "Stop rate by market, subscribers who started on 26 Dec 2005" });
  chart(p, "price", { x: 660, y: 464, w: 600, h: 216 }, "lineChart", {
    category: { t: "Calendar", c: "Year Month" }, y: ["Avg Calendar Unit Price under 100", "Avg Book Unit Price under 100"], legendPos: "Top",
    filters: [rangeFilter("Calendar", "Year", 2015, 2016, "comp-price")], title: "Average unit price by month, products under $100 (USD), 2015-2016" });
}
// 5 Rewrite lab
{
  const p = newPage("rewrite", "Rewrites");
  frame(p, "Rewrite lab", "Which query forms should we replace, and which rewrites change the answer?", "Headline Rewrites");
  card(p, "kpi", { ...KPI, w: 1240 }, ["Join Inflation Factor", "Unrecognised States", "States without Top Product", "Holiday Ship-or-Bill Lines", "Variants with Different Result"]);
  chart(p, "tests", { x: 20, y: MAIN.y, w: 620, h: MAIN.h }, "clusteredBarChart", {
    category: { t: "Benchmark Results", c: "Test" }, series: { t: "Benchmark Results", c: "Variant Role" }, y: ["Median Runtime (ms)"], logY: true,
    filters: [catFilter("Pattern", "Pattern No", [9, 10, 11, 12], "rw-tests")], title: "Patterns 9 to 12: naive, recommended and alternative forms (median ms, log)" });
  chart(p, "inflation", { x: 660, y: MAIN.y, w: 600, h: 216 }, "clusteredBarChart", {
    category: AF, series: AS, y: [AV], logY: true, filters: [analytics("join_inflation_by_state", "infl"), rangeFilter("Analytics Results", "Item Sort", itemSort("join_inflation_by_state", 1), itemSort("join_inflation_by_state", 4), "infl-top")],
    title: "True orders vs rows after joining to ZIP codes (four largest states, log)" });
  chart(p, "absence", { x: 660, y: 464, w: 600, h: 216 }, "clusteredColumnChart", {
    category: AF, y: [AV], defaultColour: C.grey, labels: true, filters: [analytics("states_without_product", "abs")], title: "States with no order for each top-10 product (product id)" });
}
// 6 Subscriber base
{
  const p = newPage("subscribers", "Subscribers");
  frame(p, "Subscriber base", "How large is the active subscriber base, and what moves it?", "Headline Subscriber Base", NOTE.model);
  card(p, "kpi", { ...KPI, w: 960 }, ["Active Subscribers", "Subscriber Starts", "Subscriber Stops", "Net Subscriber Change"]);
  slicer(p, "market", { x: 1000, y: KPI.y, w: 260, h: KPI.h }, { t: "Subscribers", c: "Market" }, "Market");
  chart(p, "active", { x: 20, y: MAIN.y, w: 820, h: MAIN.h }, "lineChart", {
    category: { t: "Calendar", c: "Date" }, y: ["Active Subscribers"], scalarX: true,
    filters: [rangeFilter("Calendar", "Year", 2000, 2006, "sub-active"), catFilter("Calendar", "DOM", [1], "sub-dom")],
    title: "Active subscribers on the first day of each month (event method)" });
  chart(p, "flows", { x: 860, y: MAIN.y, w: 400, h: 216 }, "clusteredColumnChart", {
    category: { t: "Calendar", c: "Year" }, y: ["Subscriber Starts", "Subscriber Stops"], filters: [rangeFilter("Calendar", "Year", 2000, 2006, "sub-flows")],
    title: "Starts and stops by year" });
  chart(p, "markets", { x: 860, y: 464, w: 400, h: 216 }, "clusteredBarChart", {
    category: { t: "Subscribers", c: "Market" }, y: ["Active Subscribers"], defaultColour: C.teal, labels: true, title: "Active subscribers by market (end of data)" });
}
// 7 Household activity
{
  const p = newPage("households", "Households");
  frame(p, "Household activity", "How many households are active on a rolling window, and how is that changing?", "Headline Households", NOTE.model);
  card(p, "kpi", { ...KPI, w: 960 }, ["Active Households", "Ordering Households", "Household Entries", "Household Exits"]);
  slicer(p, "window", { x: 1000, y: KPI.y, w: 260, h: KPI.h }, { t: "Active Window Days", c: "Active Window Days" }, "Active window (days)");
  chart(p, "active", { x: 20, y: MAIN.y, w: 820, h: MAIN.h }, "lineChart", {
    category: { t: "Calendar", c: "Date" }, y: ["Active Households"], scalarX: true,
    filters: [rangeFilter("Calendar", "Year", 2009, 2016, "hh-active"), catFilter("Calendar", "DOM", [1], "hh-dom")],
    title: "Households with an order in the window ending on the first day of each month" });
  chart(p, "flows", { x: 860, y: MAIN.y, w: 400, h: 216 }, "clusteredColumnChart", {
    category: { t: "Calendar", c: "Year" }, y: ["Household Entries", "Household Exits"], filters: [rangeFilter("Calendar", "Year", 2009, 2017, "hh-flows")],
    title: "Households entering and leaving the active base (365-day window)" });
  chart(p, "orders", { x: 860, y: 464, w: 400, h: 216 }, "clusteredColumnChart", {
    category: { t: "Calendar", c: "Year" }, y: ["Orders"], defaultColour: C.grey, filters: [rangeFilter("Calendar", "Year", 2009, 2016, "hh-orders")], title: "Orders by year" });
}
// 8 Prices and holidays
{
  const p = newPage("prices", "Prices");
  frame(p, "Prices and holidays", "How often do prices reach new highs, and do national holidays move demand?", "Headline Prices and Holidays",
    "Method: cards and the two right-hand charts are DAX measures on the offline extracts; the event study is computed in the Python notebooks.");
  card(p, "kpi", { ...KPI, w: 1240 }, ["Record Price Days", "Price Increase Days", "Products with Price History", "Average Days Since Holiday", "Orders per Day"]);
  chart(p, "event", { x: 20, y: MAIN.y, w: 700, h: MAIN.h }, "clusteredColumnChart", {
    category: AF, y: [AV], defaultColour: C.teal, filters: [analytics("holiday_event_study", "event")],
    title: "Orders vs same-year weekday average, by days since a national holiday (1 = average)" });
  chart(p, "records", { x: 740, y: MAIN.y, w: 520, h: 216 }, "clusteredColumnChart", {
    category: { t: "Products", c: "Record Price Days" }, y: ["Products"], defaultColour: C.grey, labels: true, precision: 0, title: "Products by number of record-price days (first ship date counts)" });
  chart(p, "holiday", { x: 740, y: 464, w: 520, h: 216 }, "clusteredBarChart", {
    category: { t: "Calendar", c: "Most Recent National Holiday" }, y: ["Orders"], defaultColour: C.teal, labels: true, precision: 0, sort: { m: "Orders" },
    filters: [catFilter("Calendar", "Year", [2015], "pr-hol"), topN("Calendar", "Most Recent National Holiday", "Orders", 5, "pr-top")],
    title: "2015 orders by most recent national holiday (top five)" });
}
// 9 Geography and data quality
{
  const p = newPage("quality", "Data quality");
  frame(p, "Geography and data quality", "Where is population concentrated, and where is our reference data wrong?", "Headline Data Quality",
    "Method: DAX measures on the offline extracts (census and orders), re-computed in Python; the cumulative share curve is computed in the notebooks. A blank state is an order with no state code.");
  card(p, "kpi", { ...KPI, w: 1240 }, ["Unrecognised State Orders", "Orders ZIP Not in Census", "Orders without Customer", "Top ZIP Share of State", "Population"]);
  chart(p, "share", { x: 20, y: MAIN.y, w: 620, h: MAIN.h }, "clusteredBarChart", {
    category: { t: "ZipCensus", c: "Stab" }, y: ["Top ZIP Share of State"], defaultColour: C.teal, labels: true, sort: { m: "Top ZIP Share of State" },
    filters: [topN("ZipCensus", "Stab", "Top ZIP Share of State", 12, "q-top")],
    title: "Largest single ZIP code's share of state population (top 12 states)" });
  table(p, "states", { x: 660, y: MAIN.y, w: 600, h: 216 }, [{ t: "Orders", c: "State" }, "Unrecognised State Orders"], "Order state codes not in the census list",
    [catFilter("Orders", "Is Recognised State", ["No"], "q-states")], { widths: [260, 300], sort: { m: "Unrecognised State Orders", dir: "Descending" } });
  chart(p, "lorenz", { x: 660, y: 464, w: 600, h: 216 }, "lineChart", {
    category: AF, y: [AV], filters: [analytics("zip_lorenz", "lor"), catFilter("Analytics Results", "Item Sort", Array.from({ length: 21 }, (_, i) => itemSort("zip_lorenz", 1 + 5 * i)), "lor-pts")],
    title: "Cumulative population share (y) by share of ZIP codes, smallest first (x)" });
}
// 10 Glossary and method
{
  const p = newPage("glossary", "Glossary");
  frame(p, "Glossary and method", "What do the terms mean, and how were the results produced?", null,
    "Verdicts: Supported when every part of the rule holds, Partly supported when some parts hold, Rejected when none hold.");
  const terms = [
    ["Naive form", "The query as first written in the reference material, before any rewrite or index."],
    ["Recommended form", "The rewrite or index design the reference proposes; it must return the same rows to count."],
    ["Speed-up", "Median runtime of the naive form divided by that of the recommended form; below 1 means the recommendation was slower."],
    ["Gain class", "Large (10x or more), material (2x to 10x), small (1.2x to 2x) or none, judged on the lower end of the 95% interval."],
    ["Correctness finding", "A supposedly equivalent rewrite that returns a different answer on this data."],
    ["Selectivity", "The share of rows a filter keeps; indexes help when it is small."],
    ["Sargable", "A predicate the engine can answer from an index: the column stands alone, compared with a constant of its own type."],
    ["Scaling exponent", "Slope of log runtime on log rows: about 1 grows linearly with data, about 0 stays constant."],
    ["Event method", "Counting active members from start (+1) and stop (-1) events with a running total, instead of re-counting every day."],
  ];
  textbox(p, "terms", { x: 20, y: 100, w: 600, h: 580 }, [para([run("Terms", 14, C.red, "Segoe UI Semibold")])].concat(
    terms.map(([a, b]) => para([run(a + ": ", 11, C.dark, "Segoe UI Semibold"), run(b, 11, C.grey)]))), {
    background: [{ properties: { show: bool(true), color: colour(C.white) } }], border: [{ properties: { show: bool(true), color: colour("#E0E0E0"), radius: num(4) } }],
    title: [{ properties: { show: bool(false) } }], padding: [{ properties: { top: num(12), bottom: num(12), left: num(14), right: num(14) } }] });
  const method = [
    "Data: offline extracts of the source tables (_Data\\raw); the source database is never queried.",
    "Engines: SQLite (row store with B-tree indexes) and DuckDB (columnar), both loaded from the same files.",
    "Protocol: one warm-up run, then 7 timed runs (3 above 4 seconds); the median is reported with a bootstrap 95% interval.",
    "Equivalence: forms are compared only after an order-independent check that they return the same rows.",
    "Verdicts: each hypothesis has a decision rule fixed before measurement; verdicts are computed in code.",
    "Validation: every measure on these pages is re-computed in Python from the raw files and matches to 1e-9.",
    "Caveat: timings come from one laptop; ratios, growth rates and plan shapes transfer to other platforms, absolute times do not.",
  ];
  textbox(p, "method", { x: 640, y: 100, w: 620, h: 300 }, [para([run("Method", 14, C.red, "Segoe UI Semibold")])].concat(method.map((m) => para([run(m, 11, C.grey)]))), {
    background: [{ properties: { show: bool(true), color: colour(C.white) } }], border: [{ properties: { show: bool(true), color: colour("#E0E0E0"), radius: num(4) } }],
    title: [{ properties: { show: bool(false) } }], padding: [{ properties: { top: num(12), bottom: num(12), left: num(14), right: num(14) } }] });
  table(p, "rules", { x: 640, y: 410, w: 620, h: 270 }, [{ t: "Hypothesis Results", c: "Hypothesis" }, { t: "Hypothesis Results", c: "Verdict" }, { t: "Hypothesis Results", c: "Decision Rule" }],
    "Decision rules and verdicts", null, { wrap: true, widths: [70, 105, 400], sort: { t: "Hypothesis Results", c: "Hypothesis" } });
}
// DT Pattern detail (drillthrough on Pattern[Pattern])
{
  const dtFilter = "Filter" + hex("dt-pattern", 24);
  const p = newPage("detail", "Pattern detail", {
    visibility: "HiddenInViewMode",
    // DETAIL_PREVIEW=<pattern no> adds a page filter so the drill-through page can be captured for documentation; normal builds omit it
    filterConfig: { filters: [{ name: dtFilter, field: colRef("Pattern", "Pattern"), type: "Categorical", howCreated: "Drillthrough" }]
      .concat(process.env.DETAIL_PREVIEW ? [catFilter("Pattern", "Pattern No", [Number(process.env.DETAIL_PREVIEW)], "dt-preview", false)] : []) },
    pageBinding: { name: "Pod", type: "Drillthrough", parameters: [{ name: "Param_" + dtFilter, boundFilter: dtFilter, fieldExpr: colRef("Pattern", "Pattern") }] },
  });
  frame(p, "Pattern detail", "What exactly was tested for this pattern, and what does it show?", "Headline Pattern",
    "Right-click a pattern on the Executive summary and choose Drill through > Pattern detail. Speed-ups compare medians of timed runs.");
  card(p, "kpi", { ...KPI, w: 1100 }, ["Headline Speed-up", "Headline Speed-up CI Low", "Headline Speed-up CI High", "Variants Timed", "Variants with Different Result"]);
  container(p, "back", { x: 1140, y: KPI.y, w: 120, h: KPI.h, z: 600 }, {
    visualType: "actionButton",
    objects: {
      icon: [{ properties: { shapeType: str("back") }, selector: { id: "default" } }],
      text: [{ properties: { show: bool(true) } }, { properties: { text: str("Back"), fontColor: colour(C.white), fontSize: num(11) }, selector: { id: "default" } }],
      fill: [{ properties: { show: bool(true), fillColor: colour(C.grey) }, selector: { id: "default" } }],
    },
    visualContainerObjects: { visualLink: [{ properties: { show: bool(true), type: str("Back") } }], title: [{ properties: { show: bool(false) } }] },
  });
  table(p, "variants", { x: 20, y: MAIN.y, w: 820, h: MAIN.h }, [
    { t: "Benchmark Results", c: "Test" }, { t: "Benchmark Results", c: "Engine" }, { t: "Benchmark Results", c: "Variant" }, { t: "Benchmark Results", c: "Variant Role" },
    { t: "Benchmark Results", c: "Rows in Table" }, "Median Runtime (ms)", { t: "Benchmark Results", c: "Result Match" }, { t: "Benchmark Results", c: "Plan Type" }],
    "Every variant timed for this pattern", null, { wrap: true, widths: [140, 70, 170, 105, 80, 80, 70, 60] });
  table(p, "summary", { x: 860, y: MAIN.y, w: 400, h: MAIN.h }, [
    { t: "Pattern Summary", c: "Headline Comparison" }, { t: "Pattern Summary", c: "Hypothesis Verdicts" }, { t: "Pattern Summary", c: "Recommendation" }],
    "Headline comparison, verdicts and recommendation", null, { wrap: true, widths: [125, 110, 125] });
}

// ------------------------------------------------------------------ write
function writeJson(file, obj) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(obj, null, 2) + "\n", "utf8");
}
fs.rmSync(PAGES, { recursive: true, force: true });
for (const p of pages) {
  const dir = path.join(PAGES, p.id);
  writeJson(path.join(dir, "page.json"), Object.assign({ $schema: SCHEMA.page, name: p.id, displayName: p.displayName, displayOption: "FitToPage", height: H, width: W }, p.extra));
  for (const v of p.visuals) writeJson(path.join(dir, "visuals", v.name, "visual.json"), v);
}
writeJson(path.join(PAGES, "pages.json"), {
  $schema: "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
  pageOrder: pages.map((p) => p.id), activePageName: pages[0].id,
});

// theme: new file name on every build (cache-busting), registration in report.json
const themeDir = path.join(REPORT, "StaticResources", "RegisteredResources");
fs.mkdirSync(themeDir, { recursive: true });
for (const f of fs.readdirSync(themeDir)) if (/^CorporateRed-.*\.json$/.test(f)) fs.unlinkSync(path.join(themeDir, f));
const theme = JSON.parse(fs.readFileSync(THEME_SRC, "utf8"));
const themeName = `CorporateRed-${hex(JSON.stringify(theme), 8)}.json`;
theme.name = themeName;
writeJson(path.join(themeDir, themeName), theme);
const reportFile = path.join(DEF, "report.json");
const report = JSON.parse(fs.readFileSync(reportFile, "utf8"));
report.themeCollection.customTheme = { name: themeName, reportVersionAtImport: report.themeCollection.baseTheme.reportVersionAtImport, type: "RegisteredResources" };
report.resourcePackages = (report.resourcePackages || []).filter((r) => r.type !== "RegisteredResources");
report.resourcePackages.push({ name: "RegisteredResources", type: "RegisteredResources", items: [{ name: themeName, path: themeName, type: "CustomTheme" }] });
writeJson(reportFile, report);

console.log(`pages: ${pages.length}; visuals: ${pages.reduce((a, p) => a + p.visuals.length, 0)}; theme: ${themeName}`);
