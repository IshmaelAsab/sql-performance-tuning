// Shared building blocks for the generated Word documents (styles, tables, figures, captions, markdown).
"use strict";
const fs = require("fs");
const { Document, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, AlignmentType,
  HeadingLevel, LevelFormat, BorderStyle, Footer, Header, PageNumber, ImageRun, SequentialIdentifier, VerticalAlign } = require("docx");
const RED = "E60000", DARK = "4A4D4E", MID = "7F8182", LIGHT = "F4F4F4", TEAL = "007C92", WHITE = "FFFFFF", LINE = "D0D0D0";
const FONT = "Arial", CODE = "Consolas";
const W = 9600;

// ------------------------------------------------------------------ helpers
const fmtInt = (n) => Number(n).toLocaleString("en-US");
const run = (t, o = {}) => new TextRun({ text: t, font: o.font || FONT, size: o.size || 20, bold: o.bold, italics: o.italics, color: o.color || "222222" });
function rich(text, o = {}) { // **bold**, *italic*, `code`
  const out = [];
  String(text).split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/).filter(Boolean).forEach((s) => {
    if (s.startsWith("**")) out.push(...rich(s.slice(2, -2), { ...o, bold: true }));
    else if (s.startsWith("`")) out.push(run(s.slice(1, -1), { ...o, font: CODE, size: (o.size || 20) - 1, color: "3A3A3A" }));
    else if (s.length > 2 && s.startsWith("*") && s.endsWith("*")) out.push(run(s.slice(1, -1), { ...o, italics: true }));
    else out.push(run(s, o));
  });
  return out;
}
const P = (text, o = {}) => new Paragraph({ children: rich(text, o), spacing: { before: o.before ?? 60, after: o.after ?? 120, line: 276 }, alignment: o.align, keepNext: o.keepNext });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })], pageBreakBefore: true });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (text, level = 0) => new Paragraph({ numbering: { reference: "bullets", level }, children: rich(text), spacing: { before: 20, after: 60, line: 264 } });
const N = (text, ref = "numbers") => new Paragraph({ numbering: { reference: ref, level: 0 }, children: rich(text), spacing: { before: 20, after: 60, line: 264 } });
const gap = () => new Paragraph({ spacing: { before: 0, after: 120 }, children: [] });
const cellBorder = { style: BorderStyle.SINGLE, size: 4, color: LINE };
const borders = { top: cellBorder, bottom: cellBorder, left: cellBorder, right: cellBorder };

// caption above tables, below figures; SEQ fields feed the lists of tables and figures
function caption(label, text, keep = false) {
  // style Caption carries the bold dark formatting, so the lists of figures and tables pick up plain text
  return new Paragraph({ style: "Caption", keepNext: keep || label === "Table", spacing: { before: label === "Table" ? 160 : 60, after: 100 },
    children: [new TextRun({ text: `${label} ` }), new SequentialIdentifier(label), new TextRun({ text: `: ${text}` })] });
}
// cell content: string (rich, \n = new paragraph) or {code: "..."} (monospace, line per paragraph)
function cellParas(txt, size, head) {
  if (txt && typeof txt === "object" && txt.code !== undefined) {
    return String(txt.code).split("\n").map((line) => new Paragraph({ spacing: { before: 0, after: 0, line: 228 },
      children: [new TextRun({ text: line.replace(/\t/g, "    ") || " ", font: CODE, size: size - 2, color: "1F3A5F" })] }));
  }
  if (Array.isArray(txt)) return txt.flatMap((t) => cellParas(t, size, head));
  return String(txt ?? "").split("\n").map((line) => new Paragraph({ spacing: { before: 0, after: 0, line: 240 },
    children: head ? [run(line, { size, bold: true, color: WHITE })] : rich(line, { size }) }));
}
function T(headers, rows, widths, o = {}) {
  const sum = widths.reduce((a, b) => a + b, 0);
  const cw = widths.map((w) => Math.round((w * W) / sum));
  cw[cw.length - 1] += W - cw.reduce((a, b) => a + b, 0);
  const size = o.size || 16;
  const mk = (txt, i, head, zebra) => new TableCell({
    width: { size: cw[i], type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.TOP,
    shading: { type: ShadingType.CLEAR, color: "auto", fill: head ? (o.headFill || RED) : zebra ? LIGHT : WHITE },
    margins: { top: 50, bottom: 50, left: 80, right: 80 }, children: cellParas(txt, size, head),
  });
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: cw,
    rows: [new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, i) => mk(h, i, true)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: o.split ? false : true, children: r.map((c, i) => mk(c, i, false, ri % 2 === 1)) }))],
  });
}
function TC(cap, headers, rows, widths, o) { return [caption("Table", cap), T(headers, rows, widths, o), gap()]; }
function callout(title, text, colour = TEAL) {
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ cantSplit: true, children: [new TableCell({
    width: { size: W, type: WidthType.DXA },
    borders: { top: { style: BorderStyle.NONE, size: 0, color: WHITE }, bottom: { style: BorderStyle.NONE, size: 0, color: WHITE }, right: { style: BorderStyle.NONE, size: 0, color: WHITE }, left: { style: BorderStyle.SINGLE, size: 36, color: colour } },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: LIGHT }, margins: { top: 100, bottom: 100, left: 200, right: 160 },
    children: [new Paragraph({ spacing: { before: 0, after: 60 }, children: [run(title, { bold: true, color: colour, size: 20 })] }),
      ...[].concat(text).map((t) => new Paragraph({ spacing: { before: 0, after: 60, line: 264 }, children: rich(t, { size: 19 }) }))],
  })] })] });
}
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), data: b };
}
// figure: image scaled to the text width (or maxW px), with a caption below
function FIG(file, cap, maxW = 640, maxH = 820, keep = false) {
  const { w, h, data } = pngSize(file);
  let ww = maxW, hh = Math.round((h * maxW) / w);
  if (hh > maxH) { hh = maxH; ww = Math.round((w * maxH) / h); }
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 40 },
    children: [new ImageRun({ type: "png", data, transformation: { width: ww, height: hh } })] }), caption("Figure", cap, keep)];
}
// small markdown renderer for notebook text: paragraphs, bullets (2 levels), numbered lists, tables
function MD(md) {
  const out = [];
  const lines = String(md || "").split("\n");
  let para = [];
  const flush = () => { if (para.length) { out.push(P(para.join(" "))); para = []; } };
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (!l.trim()) { flush(); continue; }
    const bm = l.match(/^(\s*)[*-]\s+(.*)$/);
    if (bm) {
      flush();
      let text = bm[2];
      while (i + 1 < lines.length && /^\s{2,}\S/.test(lines[i + 1]) && !/^\s*[*-]\s/.test(lines[i + 1])) text += " " + lines[++i].trim();
      out.push(B(text, bm[1].length >= 2 ? 1 : 0)); continue;
    }
    const nm = l.match(/^\s*\d+\.\s+(.*)$/);
    if (nm) { flush(); out.push(B(nm[1])); continue; }
    if (l.trim().startsWith("|")) {
      flush();
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map((s) => s.trim());
        if (!cells.every((c) => /^:?-+:?$/.test(c))) rows.push(cells);
        i++;
      }
      i--;
      if (rows.length > 1) out.push(T(rows[0], rows.slice(1), rows[0].map(() => 1)), gap());
      continue;
    }
    if (l.startsWith("#")) { flush(); continue; }
    para.push(l.trim());
  }
  flush();
  return out;
}

function makeDoc({ title, header, version, dated, children }) {
  return new Document({
  creator: "", title,
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: FONT, size: 20 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 34, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 25, bold: true, color: DARK }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 21, bold: true, color: TEAL }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
      { id: "Caption", name: "Caption", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 17, bold: true, color: DARK }, paragraph: { spacing: { before: 60, after: 100 } } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 240 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 800, hanging: 240 } } } }] },
    ...["numbers", "numbers2", "numbers3"].map((r) => ({ reference: r, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 300 } } } }] })),
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1250, bottom: 1150, left: 1153, right: 1153 } } },
    headers: { default: new Header({ children: [new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: RED, space: 4 } }, children: [run(header, { size: 16, color: MID })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [run(`Version ${version}  |  ${dated}  |  Page `, { size: 16, color: MID }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: MID })] })] }) },
    children,
  }],
});
}

module.exports = { RED, DARK, MID, LIGHT, TEAL, WHITE, LINE, FONT, CODE, W, fmtInt, run, rich, P, H1, H2, H3, B, N, gap, caption, T, TC, callout, pngSize, FIG, MD, makeDoc };
