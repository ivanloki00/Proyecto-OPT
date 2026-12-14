// Convierte fórmulas LaTeX (el subconjunto del informe) en ecuaciones nativas de Word (OMML),
// para que Word las componga con su editor de ecuaciones en Cambria Math.
const {
  Math: OMath, MathRun, MathSubScript, MathSuperScript, MathSubSuperScript, MathSum, BuilderElement,
} = require("docx");

const SYMBOLS = {
  in: "∈", notin: "∉", subseteq: "⊆", le: "≤", leq: "≤", ge: "≥", geq: "≥", infty: "∞", pm: "±",
  times: "×", cdot: "·", dots: "…", ldots: "…", cdots: "⋯", forall: "∀", alpha: "α", beta: "β",
  gamma: "γ", delta: "δ", lambda: "λ", kappa: "κ", sigma: "σ", tau: "τ", chi: "χ", mu: "μ", ell: "ℓ",
  ast: "∗", dagger: "†", gets: "←", to: "→", sim: "∼", neq: "≠", approx: "≈", mid: "∣", vert: "|",
  lvert: "|", rvert: "|", setminus: "∖", emptyset: "∅", cup: "∪", wedge: "∧", prime: "′",
  "{": "{", "}": "}", "%": "%", "&": "&", "_": "_", "#": "#", "$": "$", "|": "‖",
};
const WORDS = new Set(["max", "min", "log", "exp", "arg", "mod"]);
const SPACES = { ",": " ", ";": " ", ":": " ", " ": " ", quad: " ", qquad: "  " };
const IGNORE = new Set(["textstyle", "displaystyle", "left", "right", "bigl", "bigr", "Bigl", "Bigr", "big",
  "Big", "nolimits", "limits", "!"]);
const SCRIPT_LETTERS = { mathcal: "script", mathbb: "doubleStruck", mathfrak: "fraktur" };

function group(s, i) { // s[i] === "{" -> [contenido, índice siguiente]
  let depth = 0;
  for (let j = i; j < s.length; j++) {
    if (s[j] === "\\") { j++; continue; }
    if (s[j] === "{") depth++;
    else if (s[j] === "}" && --depth === 0) return [s.slice(i + 1, j), j + 1];
  }
  throw new Error("Llave sin cerrar en: " + s);
}

// Run de ecuación con tamaño de letra (docx no lo expone: se añade w:rPr a mano).
function run(text, size, options = {}) {
  const r = new MathRun({ text, ...options });
  if (size) {
    const t = r.root.pop();
    r.root.push(new BuilderElement({ name: "w:rPr", children: [
      new BuilderElement({ name: "w:rFonts", attributes: {
        ascii: { key: "w:ascii", value: "Cambria Math" }, hAnsi: { key: "w:hAnsi", value: "Cambria Math" } } }),
      new BuilderElement({ name: "w:sz", attributes: { val: { key: "w:val", value: size } } }),
    ] }));
    r.root.push(t);
  }
  return r;
}

function parse(s, ctx) {
  const out = [];
  let i = 0;

  const readArgument = () => { // argumento de _ o ^: {…}, \orden o un carácter
    while (s[i] === " ") i++;
    if (s[i] === "{") { const [c, j] = group(s, i); i = j; return c; }
    if (s[i] === "\\") { const m = /^\\([A-Za-z]+|.)/.exec(s.slice(i)); i += m[0].length; return m[0]; }
    return s[i++];
  };

  // Lee un átomo (con sus subíndices/superíndices). Devuelve una lista de componentes o null.
  const readAtom = () => {
    while (i < s.length && /\s/.test(s[i])) i++;
    if (i >= s.length) return null;
    let base;
    let isSum = false;
    const ch = s[i];
    if (ch === "{") { const [c, j] = group(s, i); i = j; base = parse(c, ctx); }
    else if (ch === "\\") {
      const m = /^\\([A-Za-z]+|.)/.exec(s.slice(i));
      const cmd = m[1];
      i += m[0].length;
      if (cmd === "sum") isSum = true;
      else if (IGNORE.has(cmd)) return [];
      else if (SPACES[cmd]) base = [run(SPACES[cmd], ctx.size)];
      else if (SCRIPT_LETTERS[cmd]) { const [c, j] = group(s, i); i = j; base = [run(c, ctx.size, { script: SCRIPT_LETTERS[cmd] })]; }
      else if (["mathrm", "text", "textrm", "operatorname", "mathit"].includes(cmd)) {
        const [c, j] = group(s, i); i = j; base = [run(c, ctx.size, { style: cmd === "mathit" ? "italic" : "plain" })];
      } else if (cmd === "mathbf" || cmd === "textbf") { const [c, j] = group(s, i); i = j; base = [run(c, ctx.size, { style: "bold" })]; }
      else if (cmd === "bmod") base = [run(" mod ", ctx.size, { style: "plain" })];
      else if (WORDS.has(cmd)) base = [run(cmd, ctx.size, { style: "plain" })];
      else if (SYMBOLS[cmd] !== undefined) base = [run(SYMBOLS[cmd], ctx.size)];
      else { console.warn("latexmath: orden desconocida \\" + cmd); base = [run(cmd, ctx.size)]; }
    } else if (/[0-9]/.test(ch)) {
      const m = /^[0-9]+(\.[0-9]+)?/.exec(s.slice(i)); i += m[0].length; base = [run(m[0], ctx.size)];
    } else if (ch === "_" || ch === "^") base = [run("", ctx.size)]; // índice sin base: $^{*}$
    else {
      i++;
      const map = { "-": "−", "*": "∗", "'": "′", "~": " " };
      base = [run(map[ch] ?? ch, ctx.size)];
    }

    let sub = null;
    let sup = null;
    for (;;) {
      while (s[i] === " ") i++;
      if (s[i] === "_" && sub === null) { i++; sub = parse(readArgument(), { ...ctx, size: ctx.size && ctx.size - 4 }); }
      else if (s[i] === "^" && sup === null) { i++; sup = parse(readArgument(), { ...ctx, size: ctx.size && ctx.size - 4 }); }
      else break;
    }

    if (isSum) {
      // La base del sumatorio es el siguiente término: un paréntesis completo o un átomo.
      while (s[i] === " ") i++;
      let body;
      const open = /^(\\bigl)?\(/.exec(s.slice(i));
      if (open) {
        let depth = 0;
        let j = i;
        for (; j < s.length; j++) {
          if (s[j] === "(") depth++;
          else if (s[j] === ")" && --depth === 0) break;
        }
        body = parse(s.slice(i, j + 1), ctx);
        i = j + 1;
      } else body = readAtom() || [];
      return [new MathSum({ children: body, subScript: sub || undefined, superScript: sup || undefined,
        limits: ctx.display ? "aboveBelow" : "side" })];
    }
    if (sub && sup) return [new MathSubSuperScript({ children: base, subScript: sub, superScript: sup })];
    if (sub) return [new MathSubScript({ children: base, subScript: sub })];
    if (sup) return [new MathSuperScript({ children: base, superScript: sup })];
    return base;
  };

  for (;;) {
    const atom = readAtom();
    if (atom === null) break;
    out.push(...atom);
  }
  return out;
}

// size en medios puntos (como en docx); display: límites del sumatorio arriba y abajo.
function toMath(tex, { size, display = false } = {}) {
  return new OMath({ children: parse(tex, { size, display }) });
}

module.exports = { toMath };
