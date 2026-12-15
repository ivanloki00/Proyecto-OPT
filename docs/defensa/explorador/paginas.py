"""Páginas del explorador que no son código: Informe, IA y Defensa.

Todo se genera a partir del repositorio (informe LaTeX, tablas generadas, código y
ia_salidas.json), así que basta con volver a ejecutar build.py si algo cambia.
Los enlaces azules abren el archivo en la línea exacta, en VS Code o dentro de la
app; no llevan rutas absolutas, así que el HTML sirve en cualquier ordenador.
"""
import html
import json
import re
from pathlib import Path
from urllib.parse import quote

E = html.escape


# ---------------------------------------------------------------- utilidades
def lineas(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")


def buscar(path, patron):
    """Número de línea (desde 1) de la primera línea que contiene el patrón."""
    for i, l in enumerate(lineas(path), 1):
        if patron in l:
            return i
    raise SystemExit(f"Ancla no encontrada en {path.name}: {patron!r}")


def vsc(root, rel, linea=None, texto=None):
    """Enlace a un archivo del repositorio, en la línea indicada.

    No se guarda ninguna ruta absoluta: el navegador calcula la carpeta del
    repositorio al hacer clic, así que el HTML funciona en cualquier ordenador.
    Según el modo elegido en la app se abre en VS Code o en el navegador.
    """
    if not (root / rel).exists():
        raise SystemExit(f"Enlace a un archivo que no existe: {rel}")
    etiqueta = texto or (f"{Path(rel).name}:{linea}" if linea else Path(rel).name)
    return (f'<a class="vs" href="{rel_web(rel)}" target="_blank" data-rel="{E(rel)}" '
            f'data-line="{linea or ""}" title="Abrir el archivo">{E(etiqueta)}</a>')


def rel_web(rel):
    """Ruta relativa desde docs/defensa/explorador/ para abrir en el navegador."""
    return "../../../" + quote(rel)


def balanceado(s, inicio):
    """Contenido entre llaves a partir de s[inicio] == '{'."""
    nivel = 0
    for i in range(inicio, len(s)):
        if s[i] == "{":
            nivel += 1
        elif s[i] == "}":
            nivel -= 1
            if nivel == 0:
                return s[inicio + 1:i], i + 1
    raise ValueError("llaves sin cerrar")


def comando(s, nombre, fn):
    """Sustituye \\nombre{...} (con llaves anidadas) por fn(contenido)."""
    out, i, clave = "", 0, "\\" + nombre + "{"
    while True:
        j = s.find(clave, i)
        if j < 0:
            return out + s[i:]
        dentro, fin = balanceado(s, j + len(clave) - 1)
        out += s[i:j] + fn(dentro)
        i = fin


SIMBOLOS = {r"\infty": "∞", r"\dagger": "†", r"\pm": "±", r"\in": "∈", r"\ge": "≥", r"\le": "≤",
            r"\forall": "∀", r"\cdot": "·", r"\times": "×", r"\dots": "…", r"\sigma": "σ", r"\kappa": "κ",
            r"\lambda": "λ", r"\ell": "ℓ", r"\sum": "Σ", r"\subseteq": "⊆", r"\mathrm": ""}


def mates(m):
    """Fórmula LaTeX sencilla a HTML (subíndices, superíndices y símbolos)."""
    for k in sorted(SIMBOLOS, key=len, reverse=True):
        m = m.replace(k, SIMBOLOS[k])
    m = re.sub(r"_\{([^{}]*)\}", r"<sub>\1</sub>", m)
    m = re.sub(r"\^\{([^{}]*)\}", r"<sup>\1</sup>", m)
    m = re.sub(r"_(\w)", r"<sub>\1</sub>", m)
    m = re.sub(r"\^(\w)", r"<sup>\1</sup>", m)
    m = m.replace("{", "").replace("}", "").replace("\\,", " ").replace("\\", "")
    return f"<i>{m}</i>" if re.fullmatch(r"[A-Za-z]", m) else m


def tex_html(s):
    """Texto LaTeX del informe a HTML legible (sin escapar el HTML generado)."""
    s = E(s, quote=False)
    s = re.sub(r"\$([^$]+)\$", lambda m: mates(m.group(1)), s)
    for cmd, tag in (("emph", "i"), ("textit", "i"), ("textbf", "b")):
        s = comando(s, cmd, lambda x, t=tag: f"<{t}>{x}</{t}>")
    s = comando(s, "cite", lambda x: "")
    s = comando(s, "ref", lambda x: "")
    s = s.replace("\\LaTeX{}", "LaTeX").replace("\\LaTeX", "LaTeX").replace("``", "“").replace("''", "”")
    s = s.replace("~", " ").replace("\\,", " ").replace("--", "–").replace("\\%", "%").replace("\\ ", " ")
    s = re.sub(r"\\[a-zA-Z]+\*?", "", s)
    return s.replace("{", "").replace("}", "")


def caption(tex):
    j = tex.find("\\caption{")
    return tex_html(balanceado(tex, j + len("\\caption"))[0]) if j >= 0 else ""


def tabla_tex(path):
    """Tabla generada (booktabs) a HTML."""
    tex = path.read_text(encoding="utf-8")
    cuerpo = tex.split("\\toprule", 1)[1].split("\\bottomrule", 1)[0]
    filas = []
    for fila in cuerpo.split("\\\\"):
        fila = re.sub(r"\\(midrule|cmidrule\([a-z]*\)\{[^}]*\})", "", fila).strip()
        if not fila:
            continue
        celdas = []
        for c in fila.split("&"):
            c = c.strip()
            span = 1
            mm = re.match(r"\\multicolumn\{(\d+)\}\{\w\}\{(.*)\}$", c)
            if mm:
                span, c = int(mm.group(1)), mm.group(2)
            c = re.sub(r"\\,\{\\scriptsize\$\\pm\$([\d.]+)\}", r" PMSTART\1PMEND", c)
            c = re.sub(r"(\d)\\,(\d)", r"\1 \2", c)
            c = tex_html(c).replace("PMSTART", "<small>±").replace("PMEND", "</small>")
            celdas.append((c, span))
        filas.append(celdas)
    head = "".join(f'<th colspan="{s}">{c}</th>' for c, s in filas[0])
    body = "".join("<tr>" + "".join(f'<td colspan="{s}">{c}</td>' for c, s in f) + "</tr>" for f in filas[1:])
    return f'<div class="tw"><table class="dt"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>', caption(tex)


def md_html(t):
    """Markdown sencillo (el de las respuestas del agente) a HTML."""
    out, i, L = [], 0, t.split("\n")

    def inline(s):
        s = E(s, quote=False)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<!\*)\*([^*\s][^*]*)\*(?!\*)", r"<i>\1</i>", s)
        return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)

    while i < len(L):
        l = L[i]
        if l.strip().startswith("```"):
            j = i + 1
            while j < len(L) and not L[j].strip().startswith("```"):
                j += 1
            out.append("<pre>" + E("\n".join(L[i + 1:j])) + "</pre>")
            i = j + 1
            continue
        if l.strip().startswith("|"):
            j = i
            while j < len(L) and L[j].strip().startswith("|"):
                j += 1
            rows = [r.strip().strip("|").split("|") for r in L[i:j] if not re.fullmatch(r"\|[\s:|-]+\|", r.strip())]
            out.append('<div class="tw"><table class="dt">' + "".join(
                "<tr>" + "".join(f"<{'th' if k == 0 else 'td'}>{inline(c.strip())}</{'th' if k == 0 else 'td'}>" for c in r) + "</tr>"
                for k, r in enumerate(rows)) + "</table></div>")
            i = j
            continue
        if re.match(r"\s*([-*]|\d+\.)\s", l):
            j = i
            items = []
            while j < len(L) and (re.match(r"\s*([-*]|\d+\.)\s", L[j]) or (L[j].startswith("  ") and L[j].strip())):
                if re.match(r"\s*([-*]|\d+\.)\s", L[j]):
                    items.append(re.sub(r"^\s*([-*]|\d+\.)\s", "", L[j]))
                else:
                    items[-1] += " " + L[j].strip()
                j += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            i = j
            continue
        if l.startswith("#"):
            out.append(f"<h5>{inline(l.lstrip('#').strip())}</h5>")
        elif l.strip() in ("---", "***"):
            out.append("<hr>")
        elif l.strip():
            out.append(f"<p>{inline(l)}</p>")
        i += 1
    return "".join(out)


# ---------------------------------------------------------------- Informe
REGLAS = [
    # (regla, formulación, ancla es, ancla en, nº ecuación, métodos MILP, función evaluador, tests)
    ("H0 · cualificación", "x<sub>nds</sub> solo existe si s ∈ S<sub>n</sub>", "Solo la creamos cuando", "We only create it", "",
     ["_create_decision_variables"], ["validate_schedule"], "H04, H05"),
    ("H1 · un turno al día", "Σ<sub>s</sub> x<sub>nds</sub> ≤ 1", r"\tag{H1}", r"\tag{H1}", "(H1)",
     ["_add_uniqueness_constraints"], ["validate_schedule"], "test_daily_uniqueness_and_skill_are_hard_constraints"),
    ("H2 · cobertura", "Σ<sub>n</sub> x<sub>nds</sub> ≥ 1", r"\tag{H2}", r"\tag{H2}", "(H2)",
     ["_add_coverage_constraints"], ["validate_schedule"], "H02, H03 (demanda 0 también se cubre)"),
    ("S1 · demanda", "z<sub>ds</sub> ≥ ±(c<sub>ds</sub> − q<sub>ds</sub>)", r"\emph{S1 y S2.}", r"\emph{S1 and S2.}", "",
     ["_add_demand_deviation_variables"], ["_demand_penalty"], "S01"),
    ("S2 · asignaciones", "a<sub>n</sub> + e<sub>n</sub> ≥ L<sup>A</sup>, a<sub>n</sub> − e<sub>n</sub> ≤ U<sup>A</sup>", r"\emph{S1 y S2.}", r"\emph{S1 and S2.}", "",
     ["_add_assignment_deviation_variables"], ["_range_deviation"], "S02"),
    ("Indicador AND", "h ≤ b<sub>j</sub>, h ≥ Σ b<sub>j</sub> − k + 1", r"\label{eq:and}", r"\label{eq:and}", "(1)",
     ["_all_match_indicator"], [], "lo usan S3, S4 y S7"),
    ("S3 y S4 · rachas", "rachas cortas con bordes + ventanas de U+1 días", r"\label{eq:windows}", r"\label{eq:windows}", "(2)",
     ["_add_streak_penalty_variables", "_add_streak_terms"], ["_streak_deviation"], "S03–S07"),
    ("S5 · fin de semana completo", "g ≥ ±(w<sub>sáb</sub> − w<sub>dom</sub>)", r"\emph{S5,", r"\emph{S5,", "",
     ["_add_weekend_penalty_terms"], ["_complete_weekend_penalty"], "S08–S10, S12"),
    ("S6 · mismo turno", "v ≥ x<sub>nsp</sub> + w<sub>nu</sub> − x<sub>nup</sub> − 1", r"\label{eq:s6}", r"\label{eq:s6}", "(3)",
     ["_add_weekend_penalty_terms"], ["_same_shift_weekend_penalty"], "S11, S12"),
    ("S7 · patrones", "un indicador AND por patrón y día de inicio", r"\emph{S7,", r"\emph{S7,", "",
     ["_add_pattern_terms", "_shift_match"], ["_pattern_penalty"], "S13–S15"),
    ("S8 y S9 · peticiones", "suman w<sub>nd</sub> o x<sub>ndp</sub>, sin variables nuevas", r"\emph{S8 y S9", r"\emph{S8 and S9", "",
     ["_add_preference_terms"], ["evaluate_schedule"], "S16–S19"),
    ("Objetivo", "min P<sub>1</sub> + … + P<sub>9</sub>", r"\subsection{Objetivo", r"\subsection{Objective", "",
     ["_set_objective"], ["evaluate_schedule"], "X01 (las nueve a la vez)"),
    ("Cota inferior", "P<sub>1</sub> + P<sub>2</sub> ≥ Σ q<sub>ds</sub> − Σ U<sup>A</sup><sub>n</sub>", r"\label{eq:bound}", r"\label{eq:bound}", "(4)",
     [], [], "coincide con los óptimos de MILP-1"),
]

CIFRAS = [
    ("Selección del solver", "Los tres demuestran el óptimo en 01–05 en menos de 45 s. En 06 / 07: CBC 190 / 315, SCIP 530 / 486, HiGHS 670 / 642. Friedman p = 0,223.", "VII-A, Tabla III"),
    ("Ajuste de VNS-Tabu", "78 ejecuciones (13 configuraciones × 3 × instancias 01 y 06). Sin block_swap la media en 06 sube de 36,3 a 57,0; solo con cell, 63,0. El resto, entre 35,0 y 41,0.", "VII-B"),
    ("Comparación", "VNS-Tabu tiene la mejor media y la menor desviación en las 7 instancias. Friedman p = 1,1·10⁻⁴; Wilcoxon-Holm p<sub>H</sub> = 0,047 frente a LS, GA y RS.", "VII-C, Tabla IV"),
    ("VNS-Tabu frente al MILP", "En 01–05 queda entre un 0,19 % y un 1,46 % del óptimo. En 06 y 07 baja de 190 a 35,1 y de 315 a 66,9. Wilcoxon p = 0,938.", "VII-C"),
    ("Convergencia", "En 06 baja del valor del MILP hacia 1,5 s en las 5 ejecuciones; LS tarda 22–31 s y el GA no llega. En 01 queda a 10 puntos o menos entre 4 y 17 s.", "VII-C, Fig. 3"),
    ("Cota inferior", "Cotas 150, 160, 195, 230, 211 frente a óptimos 162, 185, 198, 232, 213; en 06 y 07, 0 y 27.", "VII-C, ec. (4)"),
]


def pagina_informe(root):
    es, en = root / "docs/informe/latex/main_es.tex", root / "docs/informe/latex/main.tex"
    milp, ev = root / "src/milp.py", root / "src/schedule_evaluator.py"
    filas = []
    for regla, formula, a_es, a_en, eq, metodos, funcs, tests in REGLAS:
        inf = (vsc(root, "docs/informe/latex/main_es.tex", buscar(es, a_es), f"es:{buscar(es, a_es)}") + " "
               + vsc(root, "docs/informe/latex/main.tex", buscar(en, a_en), f"en:{buscar(en, a_en)}"))
        cod = "<br>".join(vsc(root, "src/milp.py", buscar(milp, f"def {m}"), m) for m in metodos) or "—"
        eva = "<br>".join(vsc(root, "src/schedule_evaluator.py", buscar(ev, f"def {f}"), f) for f in funcs) or "—"
        filas.append(f"<tr><td><b>{E(regla)}</b></td><td>{formula}</td><td>{E(eq)}</td><td>{inf}</td>"
                     f"<td>{cod}</td><td>{eva}</td><td>{E(tests)}</td></tr>")
    mapa = ('<div class="tw"><table class="dt map"><thead><tr><th>Regla</th><th>Formulación</th><th>Ec.</th>'
            '<th>Informe (LaTeX)</th><th>milp.py</th><th>Evaluador</th><th>Tests / casos a mano</th></tr></thead>'
            f'<tbody>{"".join(filas)}</tbody></table></div>')

    tablas = ""
    for nombre, titulo in (("tab_instances", "Tabla I · Instancias y tamaño del modelo"),
                           ("tab_milp_solvers", "Tabla III · Solvers del MILP"),
                           ("tab_metaheuristics", "Tabla IV · Comparación de métodos")):
        t, cap = tabla_tex(root / f"docs/informe/latex/tables/es/{nombre}.tex")
        tablas += f'<div class="card"><h4>{E(titulo)}</h4>{t}<p class="cap">{cap}</p></div>'

    figs = ""
    for nombre, titulo in (("fig_neighbourhoods", "Fig. 1 · Vecindarios"), ("fig_convergence", "Fig. 3 · Convergencia"),
                           ("fig_penalties", "Fig. 4 · Penalización por familia")):
        cap = caption((root / f"docs/informe/latex/figures/es/{nombre}.tex").read_text(encoding="utf-8"))
        src = rel_web(f"docs/informe/latex/figures/es/{nombre}.png")
        figs += f'<figure class="card"><h4>{E(titulo)}</h4><img src="{src}" alt="{E(titulo)}" loading="lazy"><figcaption>{cap}</figcaption></figure>'

    cifras = "".join(f'<div class="card"><h4>{E(t)}</h4><p>{x}</p><p class="cap">Informe, {E(s)}</p></div>' for t, x, s in CIFRAS)
    pdf_es, pdf_en = rel_web("docs/informe/informe_IEEE_es.pdf"), rel_web("docs/informe/informe_IEEE.pdf")
    return f"""
<section class="pg-head"><p class="tag">Informe y código fuente LaTeX</p><h2>El informe, enlazado al código</h2>
<p>Cada regla del modelo lleva a su línea en el LaTeX del informe, a su método en <code>milp.py</code>, a la función del evaluador que la puntúa y al test que la comprueba. Los enlaces azules abren el archivo en esa línea: en VS Code o, si no está instalado, dentro de esta app (selector arriba a la derecha).</p>
<div class="btns"><a class="btn" href="{pdf_en}" target="_blank">PDF entregado (inglés)</a><a class="btn" href="{pdf_es}" target="_blank">PDF en español</a>
<button class="btn" type="button" data-pdf="{pdf_es}">Ver el PDF aquí</button>
{vsc(root, "docs/informe/latex/main.tex", None, "main.tex")}{vsc(root, "docs/informe/latex/main_es.tex", None, "main_es.tex")}</div>
<div id="pdfbox" hidden><iframe title="Informe" id="pdfframe"></iframe></div></section>
<section><h3>Regla → ecuación → código → test</h3>{mapa}
<p class="cap">Números de línea calculados al generar el explorador. Los casos H01–X01 están en <code>src/hand_cases.py</code> y los comprueban <code>test_schedule_evaluator_hand_cases.py</code> y <code>test_milp_hand_cases.py</code>.</p></section>
<section><h3>Cifras principales</h3><div class="grid3">{cifras}</div></section>
<section><h3>Tablas del informe</h3><div class="grid1">{tablas}</div></section>
<section><h3>Figuras del informe</h3><div class="grid2">{figs}</div></section>"""


# ---------------------------------------------------------------- IA
def pagina_ia(root, here):
    tex = (root / "docs/informe/latex/sections/ai_use_es.tex").read_text(encoding="utf-8")
    tex = "\n".join(l for l in tex.split("\n") if not l.lstrip().startswith("%"))
    parrafos = "".join(f"<p>{tex_html(p.strip())}</p>" for p in re.split(r"\n\s*\n", tex) if p.strip())
    datos = json.loads((here / "ia_salidas.json").read_text(encoding="utf-8")) if (here / "ia_salidas.json").exists() else None
    salidas = ""
    if datos:
        m = datos["meta"]
        cats = sorted({x["categoria"] for x in datos["items"]})
        chips = '<button type="button" class="chipb on" data-cat="">Todas</button>' + "".join(
            f'<button type="button" class="chipb" data-cat="{E(c)}">{E(c)}</button>' for c in cats)
        items = "".join(
            f'<details class="ia" data-cat="{E(x["categoria"])}"><summary><span class="when">{E(x["fecha"])}</span>'
            f'<span class="pill">{E(x["categoria"])}</span><span class="why2">{E(x["nota"])}</span></summary>'
            f'<div class="prompt"><b>Petición</b><p>{E(x["peticion"][:900])}{"…" if len(x["peticion"]) > 900 else ""}</p></div>'
            f'<div class="out"><b>Salida del agente (literal)</b>{md_html(x["salida"])}</div></details>'
            for x in datos["items"])
        salidas = f"""<section><h3>Salidas más relevantes de nuestra conversación con Claude Code</h3>
<p>{m['seleccionadas']} de las {m['salidas_totales']} salidas de texto del agente ({round(100 * m['seleccionadas'] / m['salidas_totales'])} %), en {m['turnos']} turnos de conversación (9–15 dic). Se copian literalmente, con la petición que las originó; algunas están en inglés porque así se generaron. Solo se ocultan correos ajenos a la UPV. Las escogimos por mostrar decisiones, comprobaciones y fallos detectados.</p>
<div class="chips2">{chips}</div><div id="ialist">{items}</div>
<p class="cap">Generado con <code>docs/defensa/explorador/exportar_ia.py</code> desde los registros locales de Claude Code. Los registros completos no se publican en el repositorio, que es público; se conservan en local.</p></section>"""
    return f"""
<section class="pg-head"><p class="tag">Uso de IA y transparencia</p><h2>Cómo usamos la IA generativa</h2>
<p>La declaración conjunta del informe (sección II) y una selección de salidas reales de la IA. Los historiales completos de cada miembro (ChatGPT, Codex, Gemini o Claude) se conservan en sus propias cuentas.</p></section>
<section><h3>Sección II del informe</h3><div class="card prose">{parrafos}</div></section>
{salidas}"""


# ---------------------------------------------------------------- Defensa
def pagina_defensa(root):
    def cmd(c, nota):
        return f'<div class="cmd"><code>{E(c)}</code><button type="button" class="copy" data-c="{E(c)}">Copiar</button><span>{nota}</span></div>'
    v = lambda rel, t=None: vsc(root, rel, None, t)
    return f"""
<section class="pg-head"><p class="tag">Entorno de trabajo</p><h2>Código, ejecución y fuentes</h2>
<p>Acceso directo a los archivos del proyecto, los comandos para ejecutar en directo y las fuentes del informe. El código explicado, el informe y el uso de IA están en las otras pestañas.</p>
<p><code>python abrir_defensa.py</code>, desde la carpeta del proyecto, comprueba las dependencias, pasa los tests y abre VS Code con los archivos principales (o una terminal si no está instalado), esta app y el informe.</p></section>
<section class="grid2">
<div class="card"><h4>1 · Código fuente</h4><p>Proyecto en VS Code ({v(".", "abrir carpeta")}). Archivos principales:</p>
<ul><li>{v("src/milp.py")} · el modelo</li><li>{v("metaheuristicas/vns_tabu/metaheuristic.py")} · VNS-Tabu</li><li>{v("src/schedule_evaluator.py")} · el evaluador</li><li>{v("src/protocol.py")} y {v("src/runner.py")} · el protocolo</li><li>{v("experimentos/experiments_milp.py", "experiments_milp.py")} y {v("experimentos/experiments_metaheuristic.py", "experiments_metaheuristic.py")} · los experimentos</li><li>{v("README.md")} · cómo se ejecuta todo</li></ul></div>
<div class="card"><h4>2 · Ejecución en directo (terminal en la carpeta del proyecto)</h4>
{cmd("cd src && python -m unittest test_schedule_evaluator test_schedule_evaluator_hand_cases test_milp_hand_cases test_milp && cd ..", "30 tests, ~1 s")}
{cmd("python docs/defensa/ejecutar_con_log.py -i instances/03.json -d 30", "MILP con el log de OR-Tools (CBC, ~8 s)")}
{cmd("python docs/defensa/ejecutar_con_log.py -i instances/06.json -d 30 --solver SCIP", "otro solver, instancia difícil")}
{cmd("python docs/defensa/ejecutar_con_log.py -i instances/06.json -d 20 --vns", "VNS-Tabu con su desglose")}
{cmd("python entrega/tester.py -d 120 -i instances/01.json --milp", "como en el torneo (120 s; con -d 30 es más rápido)")}
{cmd("python experimentos/experiments_milp.py --stage analyze --results experimentos/resultados_benchmark.jsonl", "selección de solver: rangos y Friedman p = 0,22 (Tabla III), ~10 s")}
{cmd("python experimentos/experiments_metaheuristic.py --stage analyze --results experimentos/resultados_benchmark.jsonl", "comparación de métodos: Friedman p = 1,1·10⁻⁴, Wilcoxon-Holm p = 0,047, ~2 s")}
{cmd("python experimentos/experiments_milp.py --stage size", "tamaño del modelo por instancia (Tabla I), ~15 s")}
<p>Resultados ya guardados: {v("experimentos/resultados_benchmark.jsonl", "benchmark (343 ejecuciones)")}, {v("experimentos/resultados_tuning_vns.jsonl", "ajuste VNS")}, {v("experimentos/tablas/benchmark_por_instancia.csv", "tabla por instancia")}, {v("docs/informe/latex/data/convergence.json", "convergencia")}.</p></div>
<div class="card"><h4>3 · Informe y LaTeX</h4><p>Pestaña <b>Informe</b> de esta app: el PDF, el mapa regla → ecuación → código → test con enlaces a cada línea, las tablas y las figuras. Fuente: {v("docs/informe/latex/main.tex", "main.tex")} y {v("docs/informe/latex/main_es.tex", "main_es.tex")}.</p></div>
<div class="card"><h4>4 · Uso de IA</h4><p>Pestaña <b>IA</b>: la sección II del informe y las salidas más relevantes de Claude Code. Los historiales completos de cada miembro (ChatGPT, Codex, Gemini) se conservan en sus propias cuentas.</p></div>
</section>"""


def paginas(root, here):
    return [
        {"short": "Informe", "html": pagina_informe(root)},
        {"short": "IA", "html": pagina_ia(root, here)},
        {"short": "Defensa", "html": pagina_defensa(root)},
    ]
