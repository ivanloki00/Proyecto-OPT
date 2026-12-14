// Genera docs/informe/informe_IEEE.docx con el formato de la plantilla IEEE de conferencia (A4)
// a partir de docs/informe/latex/main.tex y de las tablas y figuras de make_assets.py.
//
//   cd docs/informe/word && npm install && node build_docx.js
//
// OJO: regenerar sobrescribe el .docx. Si ya se ha editado el Word a mano, guardar antes
// esos cambios con otro nombre o pasarlos a main.tex.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType,
  AlignmentType, BorderStyle, SectionType, TabStopType, HeadingLevel, VerticalAlign,
  HighlightColor,
} = require("docx");
const { toRuns, group } = require("./latexlite");
const { toMath } = require("./latexmath");

const LATEX = path.resolve(__dirname, "..", "latex");
// node build_docx.js      -> versión en inglés (main.tex, la de la entrega)
// node build_docx.js es   -> versión en español (main_es.tex)
const LANG = process.argv[2] === "es" ? "es" : "en";
const T = {
  en: { source: "main.tex", out: "informe_IEEE.docx", table: "TABLE", abstract: "Abstract—",
    keywords: "Index Terms—", references: "References", todo: "  [TODO: surnames, emails]", lang: "en-GB" },
  es: { source: "main_es.tex", out: "informe_IEEE_es.docx", table: "TABLA", abstract: "Resumen—",
    keywords: "Palabras clave—", references: "Referencias", todo: "  [PENDIENTE: apellidos, correos]", lang: "es-ES" },
}[LANG];
const OUT = path.resolve(__dirname, "..", T.out);

// ---------------------------------------------------------------- página (IEEE A4)
const MM = 56.6929; // twips por mm
const PAGE = { width: 11906, height: 16838 };
const MARGIN = { top: Math.round(19 * MM), bottom: Math.round(43 * MM),
  left: Math.round(14.32 * MM), right: Math.round(14.32 * MM) };
const COL_SPACE = Math.round(4.22 * MM);
const COL_W = Math.floor((PAGE.width - MARGIN.left - MARGIN.right - COL_SPACE) / 2);
const FONT = "Times New Roman";
const PT = (p) => p * 2; // tamaño en medios puntos

// ---------------------------------------------------------------- utilidades LaTeX
function stripComments(s) {
  return s.replace(/\r\n?/g, "\n").split("\n").map((l) => l.replace(/(^|[^\\])%.*$/, "$1")).join("\n");
}
function between(s, open, close) {
  const i = s.indexOf(open);
  if (i < 0) return null;
  const j = s.indexOf(close, i + open.length);
  return s.slice(i + open.length, j);
}
function argOf(s, cmd) { // contenido de \cmd{...} (llaves equilibradas)
  const i = s.indexOf(cmd + "{");
  if (i < 0) return null;
  return group(s, i + cmd.length)[0];
}
const roman = (n) => ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII",
  "XIII", "XIV", "XV"][n];

// ---------------------------------------------------------------- lectura de main.tex
const tex = stripComments(fs.readFileSync(path.join(LATEX, T.source), "utf8"));
// Macros sin argumentos de la forma \newcommand{\X}{...} del preámbulo.
const macros = [...tex.matchAll(/\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$/gm)].map((m) => [m[1], m[2]]);
const title = argOf(tex, "\\title").replace(/\\\\/g, " ");
const authors = argOf(tex, "\\IEEEauthorblockN");
const affiliation = argOf(tex, "\\IEEEauthorblockA");
const abstract = between(tex, "\\begin{abstract}", "\\end{abstract}").trim();
const keywords = between(tex, "\\begin{IEEEkeywords}", "\\end{IEEEkeywords}").trim();
const bib = {};
for (const m of between(tex, "\\begin{thebibliography}{99}", "\\end{thebibliography}")
  .split("\\bibitem").slice(1)) {
  const [key, rest] = group(m, m.indexOf("{"));
  bib[key] = m.slice(m.indexOf("}") + 1).trim();
}
const body = between(tex, "\\maketitle", "\\begin{thebibliography}")
  .replace(/\\begin\{abstract\}[\s\S]*?\\end\{IEEEkeywords\}/, "");

// Bloques en orden: section, subsection, para, eq, table, figure, pseudo.
const blocks = [];
function pushParagraphs(text) {
  for (const p of text.split(/\n\s*\n/)) {
    const t = p.trim();
    if (t) blocks.push({ type: "para", text: t });
  }
}
function readInput(file) {
  const p = path.join(LATEX, file.endsWith(".tex") ? file : file + ".tex");
  return fs.existsSync(p) ? stripComments(fs.readFileSync(p, "utf8")) : null;
}
function addInput(file) {
  const content = readInput(file);
  if (content === null) return;
  if (file.startsWith("tables/")) blocks.push({ type: "table", tex: content, label: argOf(content, "\\label") });
  else if (file.startsWith("figures/")) {
    blocks.push({ type: "figure", image: argOf(content, "\\includegraphics[width=\\columnwidth]")
      || argOf(content, "\\includegraphics[width=\\textwidth]"), caption: argOf(content, "\\caption"),
      label: argOf(content, "\\label") });
  } else { // sections/ai_use
    blocks.push({ type: "para", text: content.trim(), highlight: true });
  }
}

// Recorrido secuencial de los entornos del cuerpo.
const TOKEN = /\\section\{|\\subsection\{|\\begin\{equation\}|\\begin\{align\}|\\begin\{figure\}|\\input\{|\\IfFileExists\{/g;
let pos = 0;
let m;
while ((m = TOKEN.exec(body))) {
  pushParagraphs(body.slice(pos, m.index));
  const tok = m[0];
  let end;
  if (tok === "\\section{" || tok === "\\subsection{") {
    const [name, j] = group(body, m.index + tok.length - 1);
    end = j;
    let label = null;
    const lm = /^\s*\\label\{([^}]*)\}/.exec(body.slice(end));
    if (lm) { label = lm[1]; end += lm[0].length; }
    blocks.push({ type: tok === "\\section{" ? "section" : "subsection", text: name, label });
  } else if (tok.startsWith("\\begin{equation")) {
    end = body.indexOf("\\end{equation}", m.index) + "\\end{equation}".length;
    let e = body.slice(m.index + tok.length, end - "\\end{equation}".length);
    const label = (/\\label\{([^}]*)\}/.exec(e) || [])[1];
    e = e.replace(/\\label\{[^}]*\}/, "").trim();
    blocks.push({ type: "eq", tex: e, label });
  } else if (tok.startsWith("\\begin{align")) {
    end = body.indexOf("\\end{align}", m.index) + "\\end{align}".length;
    const e = body.slice(m.index + tok.length, end - "\\end{align}".length);
    for (const row of e.split("\\\\").map((r) => r.trim()).filter(Boolean)) {
      const tag = (/\\tag\{([^}]*)\}/.exec(row) || [])[1];
      const label = (/\\label\{([^}]*)\}/.exec(row) || [])[1];
      const clean = row.replace(/\\tag\{[^}]*\}|\\label\{[^}]*\}/g, "").replace(/&\s*&/g, "\\quad ").replace(/&/g, "");
      blocks.push({ type: "eq", tex: clean.trim(), tag, label });
    }
  } else if (tok.startsWith("\\begin{figure")) {
    end = body.indexOf("\\end{figure}", m.index) + "\\end{figure}".length;
    const f = body.slice(m.index, end);
    const tab = between(f, "\\begin{tabbing}", "\\end{tabbing}");
    const lines = tab.split("\\\\").map((l) => l.replace(/^[\s\S]*\\kill/, "")  // fila de tabuladores
      .replace(/\[\d+pt\]/, "").replace(/^\s*\n/, "")).filter((l) => l.trim());
    blocks.push({ type: "pseudo", lines, caption: argOf(f, "\\caption"), label: argOf(f, "\\label") });
  } else if (tok === "\\input{") {
    const [file, j] = group(body, m.index + tok.length - 1);
    end = j;
    addInput(file);
  } else { // \IfFileExists{file}{\input{...}}{}
    const [file, j] = group(body, m.index + tok.length - 1);
    const [yes, k] = group(body, j);
    const [, l] = group(body, k);
    end = l;
    if (fs.existsSync(path.join(LATEX, file))) addInput(argOf(yes, "\\input"));
  }
  pos = end;
  TOKEN.lastIndex = end;
}
pushParagraphs(body.slice(pos).replace(/\\end\{document\}/, ""));

// ---------------------------------------------------------------- numeración y referencias
const labels = {};
let sec = 0, sub = 0, tabN = 0, figN = 0, eqN = 0;
for (const b of blocks) {
  if (b.type === "section") { sec++; sub = 0; b.num = roman(sec); }
  if (b.type === "subsection") { sub++; b.num = String.fromCharCode(64 + sub); }
  if (b.type === "table") { tabN++; b.num = roman(tabN); }
  if (b.type === "figure" || b.type === "pseudo") { figN++; b.num = String(figN); }
  if (b.type === "eq") b.num = b.tag || String(++eqN);
  if (b.label) labels[b.label] = b.num;
}
const citeOrder = [];
function resolve(s) {
  for (const [name, def] of macros) s = s.replace(new RegExp("\\\\" + name + "(?![A-Za-z])", "g"), () => def);
  return s
    .replace(/\\eqref\{([^}]*)\}/g, (_, k) => `(${labels[k] ?? "??"})`)
    .replace(/\\ref\{([^}]*)\}/g, (_, k) => {
      if (!(k in labels)) console.warn("Referencia sin destino:", k);
      return labels[k] ?? "??";
    })
    .replace(/\\cite\{([^}]*)\}/g, (_, keys) => "[" + keys.split(",").map((k) => {
      k = k.trim();
      if (!citeOrder.includes(k)) citeOrder.push(k);
      return citeOrder.indexOf(k) + 1;
    }).join("], [") + "]")
    .replace(/\\label\{[^}]*\}/g, "")
    .replace(/\\noindent/g, "");
}

// ---------------------------------------------------------------- bloques Word
const body10 = { size: PT(10) };
const para = (children, opts = {}) => new Paragraph({
  children, alignment: AlignmentType.JUSTIFIED, indent: { firstLine: 202 },
  spacing: { after: 0, line: 240 }, ...opts,
});

function sectionHeading(b) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1, alignment: AlignmentType.CENTER,
    spacing: { before: 200, after: 100 }, keepNext: true,
    children: [new TextRun({ text: `${b.num}.\u2002`, smallCaps: true, size: PT(10) }),
      ...toRuns(resolve(b.text), { smallCaps: true, size: PT(10) })],
  });
}
function subsectionHeading(b) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2, spacing: { before: 120, after: 60 }, keepNext: true,
    children: [new TextRun({ text: `${b.num}.\u2002`, italics: true, size: PT(10) }),
      ...toRuns(resolve(b.text), { italics: true, size: PT(10) })],
  });
}
function equation(b) {
  return new Paragraph({
    tabStops: [{ type: TabStopType.CENTER, position: Math.round(COL_W / 2) },
      { type: TabStopType.RIGHT, position: COL_W }],
    spacing: { before: 60, after: 60 },
    children: [new TextRun({ text: "\t", size: PT(10) }), toMath(resolve(b.tex), { size: PT(10), display: true }),
      new TextRun({ text: `\t(${b.num})`, size: PT(10) })],
  });
}

// --- tablas: se leen del .tex generado (booktabs) y se dibujan con filetes horizontales
function parseTable(t) {
  const caption = argOf(t, "\\caption");
  const spec = argOf(t, "\\begin{tabular}").replace(/@\{\}/g, "");
  const aligns = [];
  for (let i = 0; i < spec.length; i++) {
    if ("lrc".includes(spec[i])) aligns.push(spec[i]);
    else if (spec[i] === "p") { aligns.push("p"); i = spec.indexOf("}", i); }
  }
  const specEnd = group(t, t.indexOf("\\begin{tabular}") + "\\begin{tabular}".length)[1];
  const inner = t.slice(specEnd, t.indexOf("\\end{tabular}"));
  const rows = [];
  let rule = "top";
  for (let line of inner.split(/\\\\\s*(?:\n|$)/)) {
    line = line.trim();
    while (/^\\(toprule|midrule|bottomrule|cmidrule)/.test(line)) {
      const r = /^\\(toprule|midrule|bottomrule|cmidrule)(\([a-z]+\))?(\{[^}]*\})?/.exec(line);
      if (r[1] === "midrule") rule = "mid";
      line = line.slice(r[0].length).trim();
    }
    if (!line) continue;
    const cells = [];
    let depth = 0, start = 0, inMath = false;
    for (let i = 0; i <= line.length; i++) {
      const ch = line[i];
      if (ch === "\\") { i++; continue; }
      if (ch === "$") inMath = !inMath;
      if (ch === "{") depth++;
      if (ch === "}") depth--;
      if ((ch === "&" && depth === 0 && !inMath) || i === line.length) {
        cells.push(line.slice(start, i).trim());
        start = i + 1;
      }
    }
    rows.push({ cells, ruleAbove: rule });
    rule = null;
  }
  const header = rows.findIndex((r) => r.ruleAbove === "mid");
  return { caption, aligns, rows, headerRows: header < 0 ? 1 : header };
}

function parseMulti(cell) {
  if (!cell.startsWith("\\multicolumn")) return null;
  const [n, i] = group(cell, 12);
  const [a, j] = group(cell, i);
  const [content] = group(cell, j);
  return { span: +n, align: a.replace(/@\{\}/g, "")[0] || "l", content };
}
const visible = (s) => s.replace(/\\[a-zA-Z]+|[{}$^_]/g, "").length;
function table(b) {
  const t = parseTable(b.tex);
  const n = t.aligns.length;
  // Anchos proporcionales al texto más largo de cada columna (las de párrafo, más anchas).
  const len = Array(n).fill(3);
  for (const r of t.rows) {
    let c = 0;
    for (const cell of r.cells) {
      const mc = parseMulti(cell);
      const span = mc ? mc.span : 1;
      if (span === 1) len[c] = Math.max(len[c], Math.min(visible(cell), t.aligns[c] === "p" ? 60 : 30));
      c += span;
    }
  }
  const total = len.reduce((a, b) => a + b, 0);
  const widths = len.map((l) => Math.floor((COL_W * l) / total));
  widths[n - 1] += COL_W - widths.reduce((a, b) => a + b, 0);

  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const thick = { style: BorderStyle.SINGLE, size: 8, color: "000000" };
  const thin = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
  const rows = t.rows.map((r, ri) => {
    const top = ri === 0 ? thick : r.ruleAbove === "mid" ? thin : none;
    const bottom = ri === t.rows.length - 1 ? thick : none;
    let c = 0;
    const cells = r.cells.map((cell) => {
      let span = 1, align = t.aligns[c], content = cell;
      const mc = parseMulti(cell);
      if (mc) { span = mc.span; align = mc.align; content = mc.content; }
      const quad = /^\\quad\s*/.test(content);
      content = content.replace(/^\\quad\s*/, "");
      const width = widths.slice(c, c + span).reduce((a, b) => a + b, 0);
      c += span;
      const header = ri < t.headerRows;
      return new TableCell({
        columnSpan: span, width: { size: width, type: WidthType.DXA },
        borders: { top, bottom, left: none, right: none },
        margins: { top: 10, bottom: 10, left: 50, right: 50 }, verticalAlign: VerticalAlign.CENTER,
        children: [new Paragraph({
          alignment: align === "r" ? AlignmentType.RIGHT : align === "c" || header && span > 1
            ? AlignmentType.CENTER : AlignmentType.LEFT,
          indent: quad ? { left: 120 } : undefined,
          keepNext: ri < t.rows.length - 1, // la tabla no se parte entre columnas
          children: toRuns(resolve(content), { size: PT(8), noProof: true }),
        })],
      });
    });
    return new TableRow({ children: cells, cantSplit: true, tableHeader: ri < t.headerRows });
  });
  const cap = resolve(t.caption);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 0 }, keepNext: true,
      children: [new TextRun({ text: `${T.table} ${b.num}`, size: PT(8) })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, keepNext: true, keepLines: true,
      children: toRuns(cap, { size: PT(8), smallCaps: true }) }),
    new Table({ width: { size: COL_W, type: WidthType.DXA }, columnWidths: widths, rows,
      borders: { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none } }),
    new Paragraph({ spacing: { after: 120 }, children: [] }),
  ];
}

// --- figuras
function pngSize(file) {
  const buf = fs.readFileSync(file);
  return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
}
function figure(b) {
  const file = path.join(LATEX, b.image + ".png");
  const { w, h } = pngSize(file);
  const px = Math.floor((COL_W / 1440) * 96);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 60 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file),
        transformation: { width: px, height: Math.round((px * h) / w) } })] }),
    caption(b),
  ];
}
function caption(b) {
  return new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 160 },
    children: [new TextRun({ text: `Fig. ${b.num}.\u2002`, size: PT(8) }),
      ...toRuns(resolve(b.caption), { size: PT(8) })] });
}
function pseudo(b) {
  const line = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
  const paras = b.lines.map((l) => {
    const level = (l.match(/\\>/g) || []).length;
    return new Paragraph({ indent: { left: 240 * level, hanging: 0 }, spacing: { after: 0 },
      children: toRuns(resolve(l.replace(/\\>/g, "").replace(/\\=/g, "").trim()), { size: PT(8), noProof: true }) });
  });
  return [
    new Paragraph({ spacing: { before: 160 }, children: [] }),
    new Table({ width: { size: COL_W, type: WidthType.DXA }, columnWidths: [COL_W],
      rows: [new TableRow({ cantSplit: true, children: [new TableCell({ width: { size: COL_W, type: WidthType.DXA },
        borders: { top: line, bottom: line, left: line, right: line },
        margins: { top: 60, bottom: 60, left: 100, right: 100 }, children: paras })] })] }),
    new Paragraph({ spacing: { before: 60 }, children: [] }),
    caption(b),
  ];
}

// ---------------------------------------------------------------- documento
const front = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 },
    children: toRuns(title, { size: PT(24) }) }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 },
    children: [...toRuns(authors.replace(/\\\\/g, ""), { size: PT(11) }),
      new TextRun({ text: T.todo, size: PT(9), highlight: HighlightColor.YELLOW, noProof: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 360 },
    children: toRuns(affiliation, { size: PT(10), italics: true }) }),
];

const main = [
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 },
    children: [new TextRun({ text: T.abstract, bold: true, italics: true, size: PT(9) }),
      ...toRuns(resolve(abstract), { bold: true, size: PT(9) })] }),
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 },
    children: [new TextRun({ text: T.keywords, bold: true, italics: true, size: PT(9) }),
      ...toRuns(keywords, { bold: true, italics: true, size: PT(9) })] }),
];
for (const b of blocks) {
  if (b.type === "section") main.push(sectionHeading(b));
  else if (b.type === "subsection") main.push(subsectionHeading(b));
  else if (b.type === "para") {
    const fmt = b.highlight ? { size: PT(10), highlight: HighlightColor.YELLOW } : body10;
    main.push(para(toRuns(resolve(b.text), fmt)));
  } else if (b.type === "eq") main.push(equation(b));
  else if (b.type === "table") main.push(...table(b));
  else if (b.type === "figure") main.push(...figure(b));
  else if (b.type === "pseudo") main.push(...pseudo(b));
}
main.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 100 },
  heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: T.references, smallCaps: true, size: PT(10) })] }));
for (const [i, key] of citeOrder.entries()) {
  if (!bib[key]) console.warn("Cita sin entrada en la bibliografía:", key);
  main.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, indent: { left: 360, hanging: 360 },
    spacing: { after: 20 }, tabStops: [{ type: TabStopType.LEFT, position: 360 }],
    children: [new TextRun({ text: `[${i + 1}]\t`, size: PT(8) }), ...toRuns(bib[key] || key, { size: PT(8), noProof: true })] }));
}
for (const key of Object.keys(bib)) if (!citeOrder.includes(key)) console.warn("Referencia no citada:", key);

const pageProps = { page: { size: PAGE, margin: MARGIN } };
const doc = new Document({
  creator: "Proyecto OPT", title: title,
  styles: {
    default: { document: { run: { font: FONT, size: PT(10), language: { value: T.lang } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: PT(10), color: "000000" }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: PT(10), italics: true, color: "000000" }, paragraph: { spacing: { before: 120, after: 60 }, keepNext: true } },
    ],
  },
  sections: [
    { properties: { ...pageProps }, children: front },
    { properties: { ...pageProps, type: SectionType.CONTINUOUS, column: { count: 2, space: COL_SPACE } }, children: main },
    // Un salto de sección continuo al final equilibra las dos columnas de la última página.
    { properties: { ...pageProps, type: SectionType.CONTINUOUS }, children: [new Paragraph({ children: [] })] },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log(`Escrito ${OUT}: ${blocks.filter((b) => b.type === "table").length} tablas, ` +
    `${figN} figuras, ${eqN} ecuaciones numeradas, ${citeOrder.length} referencias.`);
});
