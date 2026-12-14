// Convierte texto con un subconjunto de LaTeX ($...$, \emph, \textbf, sub/superíndices...)
// en TextRun de docx. Se usa para el cuerpo del informe y para las tablas generadas por
// make_assets.py, de modo que el Word sale de la misma fuente que la versión LaTeX.
const { TextRun } = require("docx");
const { toMath } = require("./latexmath");

const SYMBOLS = {
  sum: "∑", in: "∈", notin: "∉", subseteq: "⊆", le: "≤", leq: "≤", ge: "≥", geq: "≥",
  infty: "∞", pm: "±", times: "×", cdot: "·", dots: "…", ldots: "…", forall: "∀",
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", lambda: "λ", kappa: "κ", sigma: "σ",
  tau: "τ", chi: "χ", mu: "μ", ast: "∗", dagger: "†", gets: "←", to: "→", sim: "∼",
  bmod: " mod ", emptyset: "∅", cup: "∪", neq: "≠", approx: "≈", "{": "{", "}": "}",
  ell: "ℓ", mid: " | ", vert: "|", lvert: "|", rvert: "|", prime: "′", rightarrow: "→",
  leftarrow: "←", Rightarrow: "⇒", setminus: "∖", varepsilon: "ε", epsilon: "ε", rho: "ρ",
  pi: "π", theta: "θ", omega: "ω", Delta: "Δ", cdots: "⋯", wedge: "∧", land: "∧", lor: "∨",
  "%": "%", "&": "&", "_": "_", "#": "#", "$": "$",
};
const BINARY = new Set(["=", "+", "\u2212", "<", ">", "≤", "≥", "∈", "⊆", "←", "∼", "×", "≠", "≈", "∉"]);
const SCRIPT = { A: "𝒜", P: "𝒫", W: "𝒲", N: "𝒩" };
const IGNORE = new Set(["textstyle", "displaystyle", "left", "right", "bigl", "bigr", "Bigl",
  "Bigr", "big", "Big", "nolimits", "limits", "noindent", "centering"]);

const KNOWN_WORDS = new Set(["max", "min", "log", "exp", "arg", "argmin", "argmax"]);

const ACCENTS = { "'": "\u0301", "`": "\u0300", "~": "\u0303", '"': "\u0308", "^": "\u0302" };

// Lee un grupo {...} empezando en s[i] === "{"; devuelve [contenido, índice siguiente].
function group(s, i) {
  let depth = 0;
  for (let j = i; j < s.length; j++) {
    if (s[j] === "\\") { j++; continue; }
    if (s[j] === "{") depth++;
    else if (s[j] === "}" && --depth === 0) return [s.slice(i + 1, j), j + 1];
  }
  throw new Error("Llave sin cerrar en: " + s);
}

function readCommand(s, i) {  // s[i] === "\\"
  const m = /^\\([A-Za-z]+|.)/.exec(s.slice(i));
  return [m[1], i + m[0].length];
}

// Modo matemático: letras en cursiva, resto recto, _ y ^ como sub/superíndices.
function mathPieces(s, fmt) {
  const out = [];
  let i = 0;
  const push = (text, extra = {}) => out.push({ text, ...fmt, noProof: true, ...extra });  // fórmulas fuera del corrector
  const script = (kind) => {
    i++;
    let content;
    if (s[i] === "{") [content, i] = group(s, i);
    else if (s[i] === "\\") { const [c, j] = readCommand(s, i); content = "\\" + c; i = j; }
    else { content = s[i]; i++; }
    out.push(...mathPieces(content, { ...fmt, [kind]: true }));
  };
  while (i < s.length) {
    const ch = s[i];
    if (ch === "_") { script("sub"); continue; }
    if (ch === "^") { script("sup"); continue; }
    if (ch === "{") { const [c, j] = group(s, i); out.push(...mathPieces(c, fmt)); i = j; continue; }
    if (ch === "}") { i++; continue; }
    if (ch === " ") { i++; continue; }
    if (ch === "~") { push(" "); i++; continue; }
    if (ch === "\\") {
      const [cmd, j] = readCommand(s, i);
      i = j;
      if (cmd === ",") push(" ");
      else if (cmd === " " || cmd === ";" || cmd === ":") push(" ");
      else if (cmd === "quad") push(" ");
      else if (cmd === "qquad") push("  ");
      else if (cmd === "!") { /* nada */ }
      else if (cmd === "mathcal") { const [c, k] = group(s, i); i = k; push(SCRIPT[c] || c); }
      else if (cmd === "mathrm" || cmd === "text" || cmd === "textrm" || cmd === "operatorname") {
        const [c, k] = group(s, i); i = k; push(c);
      } else if (cmd === "mathbf") { const [c, k] = group(s, i); i = k; push(c, { bold: true }); }
      else if (cmd === "textsc") { const [c, k] = group(s, i); i = k; push(c, { smallCaps: true }); }
      else if (cmd === "textbf") { const [c, k] = group(s, i); i = k; out.push(...mathPieces(c, { ...fmt, bold: true })); }
      else if (IGNORE.has(cmd)) { /* nada */ }
      else if (SYMBOLS[cmd] !== undefined) push(SYMBOLS[cmd]);
      else {
        if (!KNOWN_WORDS.has(cmd)) console.warn("latexlite: orden matemática desconocida \\" + cmd);
        push(cmd);
      }
      continue;
    }
    if (/[A-Za-z]/.test(ch)) { push(ch, { italics: true }); i++; continue; }
    if (ch === "-") { push("−"); i++; continue; }
    if (ch === "*") { push("∗"); i++; continue; }
    if (ch === "'") { push("′"); i++; continue; }
    push(ch);
    i++;
  }
  // Espacio fino alrededor de operadores y relaciones binarias.
  return out.map((p) => (BINARY.has(p.text) && !p.sub && !p.sup ? { ...p, text: `\u2009${p.text}\u2009` } : p));
}

// Modo texto.
function textPieces(s, fmt) {
  const out = [];
  let i = 0;
  let buf = "";
  const flush = () => { if (buf) { out.push({ text: buf, ...fmt }); buf = ""; } };
  while (i < s.length) {
    const ch = s[i];
    if (ch === "$") {
      flush();
      const j = s.indexOf("$", i + 1);
      const content = s.slice(i + 1, j);
      const mark = /^\^\{?\s*(\*|\\ast|\\dagger)\s*\}?$/.exec(content);  // $^{*}$, $^{\dagger}$: marca de nota
      if (mark) out.push({ text: mark[1] === "\\dagger" ? "†" : "*", ...fmt, sup: true });
      else out.push({ math: content, size: fmt.size });  // ecuación nativa de Word (latexmath.js)
      i = j + 1;
      continue;
    }
    if (ch === "\\") {
      const [cmd, j] = readCommand(s, i);
      const styled = { emph: { italics: true }, textit: { italics: true }, textbf: { bold: true },
        texttt: { font: "Courier New", noProof: true }, textsc: { smallCaps: true }, mbox: {}, url: { font: "Courier New", noProof: true } };
      if (styled[cmd]) {
        flush();
        const [c, k] = group(s, j);
        // Identificadores en cursiva (swap\_day, HeadNurse): fuera del corrector ortográfico.
        const identifier = /^[A-Za-z]+((\\_|_)[A-Za-z]+)+$|^[A-Z]?[a-z]+[A-Z][A-Za-z]*$/.test(c.trim());
        out.push(...textPieces(c, { ...fmt, ...styled[cmd], ...(identifier ? { noProof: true } : {}) }));
        i = k;
        continue;
      }
      if (cmd === "scriptsize" || cmd === "footnotesize" || cmd === "small") {
        // {\scriptsize ...}: el resto del grupo actual, más pequeño.
        flush();
        const rest = s.slice(j);
        out.push(...textPieces(rest, { ...fmt, size: (fmt.size || 16) - 3 }));
        return out;
      }
      i = j;
      if (ACCENTS[cmd] && i < s.length) {  // \'a, \'{\i}, \~n...
        let letter = s[i];
        if (letter === "{") { const [c, k] = group(s, i); letter = c.replace("\\i", "i"); i = k; } else i++;
        buf += (letter + ACCENTS[cmd]).normalize("NFC");
        continue;
      }
      if (cmd === ",") buf += " ";
      else if (cmd === "quad") buf += " ";
      else if (cmd === " ") buf += " ";
      else if (cmd === "\\") buf += " ";
      else if (SYMBOLS[cmd] !== undefined && cmd.length === 1) buf += SYMBOLS[cmd];
      else if (cmd === "ldots" || cmd === "dots") buf += "…";
      else if (cmd === "S") buf += "§";
      // otros comandos (\label, \centering...) se ignoran
      continue;
    }
    if (ch === "{") {
      flush();
      const [c, k] = group(s, i);
      out.push(...textPieces(c, fmt));
      i = k;
      continue;
    }
    if (ch === "}") { i++; continue; }
    if (ch === "~") { buf += " "; i++; continue; }
    if (s.startsWith("---", i)) { buf += "—"; i += 3; continue; }
    if (s.startsWith("--", i)) { buf += "–"; i += 2; continue; }
    if (s.startsWith("``", i)) { buf += "“"; i += 2; continue; }
    if (s.startsWith("''", i)) { buf += "”"; i += 2; continue; }
    if (ch === "\n") { buf += " "; i++; continue; }
    buf += ch;
    i++;
  }
  flush();
  return out;
}

function toRuns(s, fmt = {}) {
  const pieces = textPieces(s.replace(/\s+/g, " "), fmt);
  const kept = pieces.filter((p) => p.math !== undefined || p.text !== "");
  // Un párrafo con solo una ecuación, Word lo muestra como ecuación de display (grande y
  // centrada); un espacio de anchura cero detrás lo mantiene en línea.
  if (kept.length && kept.every((p) => p.math !== undefined)) kept.push({ text: "\u200B", size: fmt.size, noProof: true });
  return kept.map((p) => p.math !== undefined
    ? toMath(p.math, { size: p.size })
    : new TextRun({
    text: p.text, italics: p.italics, bold: p.bold, smallCaps: p.smallCaps, font: p.font,
    size: p.size, highlight: p.highlight, noProof: p.noProof || undefined,
    subScript: p.sub && !p.sup, superScript: p.sup && !p.sub,
  }));
}

module.exports = { toRuns, group, mathPieces, textPieces };
