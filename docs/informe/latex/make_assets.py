"""Genera las tablas (.tex) y figuras (.pdf) del informe IEEE a partir de los resultados reales.

    python docs/informe/latex/make_assets.py

Fuentes (no se modifica ninguna):
    instances/*.json                          características de las instancias
    src/milp.py                               tamaño del modelo (se construye, no se resuelve)
    experimentos/resultados_benchmark.jsonl   benchmark de 120 s (343 ejecuciones)
    experimentos/resultados_sensibilidad.jsonl
    docs/informe/latex/data/convergence.json  (opcional; lo genera convergence.py)

Salida: docs/informe/latex/tables/*.tex y docs/informe/latex/figures/*.pdf.
Cada cifra del informe sale de aquí, así que se puede rastrear hasta su archivo.
Reglas: infactible, sin solución o fuera de tiempo = inf; rango por instancia según
Derrac et al. (2011) con desempate por tiempo; pruebas de Friedman y Wilcoxon (Holm).
"""

import json
import math
import os
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
TABLES = HERE / "tables"
FIGURES = HERE / "figures"
BENCHMARK = ROOT / "experimentos" / "resultados_benchmark.jsonl"
SENSITIVITY = ROOT / "experimentos" / "resultados_sensibilidad.jsonl"
CONVERGENCE = HERE / "data" / "convergence.json"
INSTANCES = [f"{i:02d}" for i in range(1, 8)]

LABELS = {
    ("milp", "scip"): "MILP (SCIP)", ("milp", "cbc"): "MILP (CBC)", ("milp", "highs"): "MILP (HiGHS)",
    ("vns_tabu", "default"): "VNS-Tabu", ("metaheuristic", "default"): "LS",
    ("genetic", "default"): "GA", ("random_search", "default"): "RS",
}
METAHEURISTICS = ["VNS-Tabu", "LS", "GA", "RS"]
SOLVERS = ["MILP (SCIP)", "MILP (CBC)", "MILP (HiGHS)"]
PENALTIES = ["demand", "assignments", "working_streaks", "free_streaks", "complete_weekends",
             "same_shift_weekends", "unwanted_patterns", "days_off", "shift_off"]

# Paleta categórica validada (orden fijo; el color sigue a la entidad).
COLOR = {"VNS-Tabu": "#257de0", "LS": "#f47230", "GA": "#00b894", "RS": "#f2a600",
         "MILP (CBC)": "#191919"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COLUMN, PAGE = 3.5, 7.16  # anchos de columna y de página IEEE (pulgadas)

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 7.5, "axes.titlesize": 7.5,
    "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "pdf.fonttype": 42, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})


# ----------------------------------------------------------------------
# Datos
# ----------------------------------------------------------------------
def load(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def objective(record):
    return float(record["objective"]) if record["status"] == "OK" else math.inf


def by_label(records):
    """{etiqueta: {instancia '01': [registros]}}"""
    data = defaultdict(lambda: defaultdict(list))
    for record in records:
        label = LABELS.get((record["method"], record["config"]))
        if label:
            data[label][record["instance"][:2]].append(record)
    return data


def mean_obj(runs):
    values = [objective(r) for r in runs]
    return math.inf if math.inf in values else statistics.fmean(values)


def sd_obj(runs):
    values = [objective(r) for r in runs if r["status"] == "OK"]
    return statistics.stdev(values) if len(values) > 1 else 0.0


def ranks(data, labels):
    """Rango medio por instancia (media de objetivo, desempate por tiempo)."""
    result = defaultdict(list)
    for inst in INSTANCES:
        keys = {l: (mean_obj(data[l][inst]), statistics.fmean(r["elapsed"] for r in data[l][inst]))
                for l in labels}
        ordered = sorted(labels, key=keys.get)
        i = 0
        while i < len(ordered):
            j = i
            while j + 1 < len(ordered) and keys[ordered[j + 1]] == keys[ordered[i]]:
                j += 1
            for l in ordered[i:j + 1]:
                result[l].append((i + j) / 2 + 1)
            i = j + 1
    return {l: statistics.fmean(v) for l, v in result.items()}


def finite(rows):
    worst = max(v for row in rows for v in row if v != math.inf) + 1
    return [[worst if v == math.inf else v for v in row] for row in rows]


def paired_blocks(data, labels, per_run):
    rows = []
    for inst in INSTANCES:
        if per_run:
            reps = set.intersection(*({r["repetition"] for r in data[l][inst]} for l in labels))
            for rep in sorted(reps):
                rows.append([objective(next(r for r in data[l][inst] if r["repetition"] == rep))
                             for l in labels])
        else:
            rows.append([mean_obj(data[l][inst]) for l in labels])
    return finite(rows)


def friedman_holm(data, labels, per_run):
    """Friedman entre todas y Wilcoxon de la mejor (rango medio) contra cada otra, con Holm."""
    rows = paired_blocks(data, labels, per_run)
    cols = list(zip(*rows))
    chi2, p = stats.friedmanchisquare(*cols) if len(labels) >= 3 else (math.nan, math.nan)
    mean_rank = {l: statistics.fmean(stats.rankdata(row)[i] for row in rows) for i, l in enumerate(labels)}
    best = min(labels, key=mean_rank.get)
    raw = []
    for l in labels:
        if l == best:
            continue
        a, b = cols[labels.index(best)], cols[labels.index(l)]
        raw.append((l, 1.0 if a == b else stats.wilcoxon(a, b).pvalue))
    raw.sort(key=lambda t: t[1])
    adjusted, running = [], 0.0
    for k, (l, pv) in enumerate(raw):
        running = max(running, min(1.0, (len(raw) - k) * pv))
        adjusted.append((l, pv, running))
    return {"n": len(rows), "chi2": chi2, "p": p, "best": best, "pairs": adjusted}


def fmt_p(p, name="p"):
    """'$p=0.223$' o '$p=3.4\\times10^{-45}$' (una sola fórmula)."""
    if p != p:  # nan
        return "--"
    if p < 1e-3:
        exponent = math.floor(math.log10(p))
        return f"${name}={p / 10 ** exponent:.1f}\\times10^{{{exponent}}}$"
    return f"${name}={p:.3f}$"


def write(name, text):
    (TABLES / name).write_text(text, encoding="utf-8")
    print("  tables/" + name)


# ----------------------------------------------------------------------
# Tablas
# ----------------------------------------------------------------------
def table_instances():
    from milp import MILP

    rows = []
    for inst in INSTANCES:
        path = ROOT / "instances" / f"{inst}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        nurses = data["nurses"]
        head = sum("HeadNurse" in n["skills"] for n in nurses)
        demand = sum(sum(s["demand"]) for s in data["shifts"])
        patterns = sum(len(n.get("unwanted_patterns", [])) for n in nurses)
        days_off = sum(len(n.get("days_off_requests", [])) for n in nurses)
        shift_off = sum(len(n.get("shift_off_requests", [])) for n in nurses)
        model = MILP(120, str(path))
        start = time.monotonic()
        model.read_problem_instance(str(path))
        solver = model._build_model(start + 600)
        build = time.monotonic() - start
        rows.append((inst, len(nurses), head, demand, patterns, days_off, shift_off,
                     len(model.variables), solver.NumVariables(), solver.NumConstraints(), build))
    body = "\n".join(
        f"{i} & {n} & {h} & {p} & {do + so} & {x:,} & {v:,} & {c:,} \\\\".replace(",", "{,}")
        for i, n, h, d, p, do, so, x, v, c, b in rows)
    demand = sorted({r[3] for r in rows})
    builds = [r[10] for r in rows]
    write("tab_instances.tex", rf"""% Generado por make_assets.py: no editar a mano.
\begin{{table}}[t]
\centering
\caption{{Instances (28 days, 5 shift types, 2 skills; total preferred demand
{" or ".join(map(str, demand))}) and size of the MILP model. HN: nurses with the HeadNurse skill;
Req.: day-off plus shift-off requests; $|x|$: assignment variables (only qualified pairs).
Building the model takes {min(builds):.2f}--{max(builds):.2f}\,s.}}
\label{{tab:instances}}
\footnotesize
\setlength{{\tabcolsep}}{{3pt}}
\begin{{tabular}}{{@{{}}lrrrrrrr@{{}}}}
\toprule
Inst. & Nurses & HN & Patterns & Req. & $|x|$ & Variables & Constraints \\
\midrule
{body}
\bottomrule
\end{{tabular}}
\end{{table}}
""")


def table_notation():
    write("tab_notation.tex", r"""% Generado por make_assets.py: no editar a mano.
\begin{table}[t]
\centering
\caption{Notation of the MILP model.}
\label{tab:notation}
\footnotesize
\begin{tabular}{@{}lp{0.6\columnwidth}@{}}
\toprule
Symbol & Meaning \\
\midrule
\multicolumn{2}{@{}l}{\emph{Sets}} \\
$N$, $D$, $S$ & nurses, days $\{0,\dots,T-1\}$ ($T=28$), shift types \\
$S_n \subseteq S$ & shifts whose required skill nurse $n$ has \\
$W$ & weekends $(s,u)$: Saturday $s=5+7k$, Sunday $u=s+1$ \\
$\mathcal{P}_n$ & unwanted patterns of nurse $n$ (sequences of shifts or OFF) \\
$R^D_n$, $R^S_n$ & day-off requests $d$ and shift-off requests $(d,p)$ of nurse $n$ \\
\multicolumn{2}{@{}l}{\emph{Parameters}} \\
$q_{ds}$ & preferred number of nurses on shift $s$, day $d$ \\
$L^A_n$, $U^A_n$ & minimum and maximum assignments of nurse $n$ \\
$L^W_n$, $U^W_n$ & minimum and maximum consecutive working days \\
$L^F_n$, $U^F_n$ & minimum and maximum consecutive free days \\
$\kappa_n$, $\sigma_n$ & 1 if nurse $n$ wants complete weekends / the same shift on both days \\
\multicolumn{2}{@{}l}{\emph{Decision variables}} \\
$x_{nds}\in\{0,1\}$ & nurse $n$ works shift $s\in S_n$ on day $d$ \\
$z_{ds}\ge 0$ & deviation from preferred demand (S1) \\
$e_n\ge 0$ & deviation from the assignment range (S2) \\
$r,\,h\in[0,1]$ & short-run and excess-window indicators (S3--S4) \\
$g_{n,su},\,v_{n,su}\in[0,1]$ & incomplete weekend (S5), different weekend shifts (S6) \\
$y\in[0,1]$ & occurrence of an unwanted pattern (S7) \\
\multicolumn{2}{@{}l}{\emph{Auxiliary expressions}} \\
$w_{nd}=\sum_{s\in S_n}x_{nds}$ & 1 if nurse $n$ works on day $d$ \\
$c_{ds}=\sum_{n:\,s\in S_n}x_{nds}$ & nurses covering shift $s$ on day $d$ \\
$\mathcal{A}(b_1,\dots,b_k)$ & AND indicator: $h\le b_j\ \forall j$, $h\ge\sum_j b_j-k+1$ \\
\bottomrule
\end{tabular}
\end{table}
""")


def table_solvers(data):
    lines, notes = [], []
    for inst in INSTANCES:
        cells = []
        for label in SOLVERS:
            runs = data[label][inst]
            value = mean_obj(runs)
            fails = sum(r["status"] != "OK" for r in runs)
            optimal = all(r.get("solver_status") == 0 for r in runs if r["status"] == "OK")
            t = statistics.fmean(r["elapsed"] for r in runs)
            if value == math.inf:
                done = sorted({f"{objective(r):.0f}" for r in runs if r["status"] == "OK"})
                notes.append(f"{label.split('(')[1][:-1]} on {inst}: {fails} of {len(runs)} runs exceeded "
                             f"120\\,s (the others returned {', '.join(done) or 'nothing'})")
                text = "$\\infty^{\\dagger}$"
            else:
                text = f"{value:.0f}{'$^{*}$' if optimal else ''}"
            cells.append(f"{text} & {t:.1f}")
        best_value = min(mean_obj(data[l][inst]) for l in SOLVERS)
        for k, label in enumerate(SOLVERS):
            if mean_obj(data[label][inst]) == best_value:
                obj, rest = cells[k].split(" & ")
                cells[k] = f"\\textbf{{{obj}}} & {rest}"
        lines.append(f"{inst} & " + " & ".join(cells) + r" \\")
    rank = ranks(data, SOLVERS)
    test = friedman_holm(data, SOLVERS, per_run=False)
    dagger = ("; $^{\\dagger}$\\,scored $\\infty$: " + "; ".join(notes)) if notes else ""
    rank_row = " & ".join(f"\\multicolumn{{2}}{{c}}{{{rank[l]:.2f}}}" for l in SOLVERS)
    write("tab_milp_solvers.tex", rf"""% Generado por make_assets.py: no editar a mano.
\begin{{table}}[t]
\centering
\caption{{MILP solver selection: mean objective over 3 runs of 120\,s and mean wall time (s).
$^{{*}}$\,optimality proven{dagger}. Friedman test (blocks = instances, $n={test['n']}$):
$\chi^2={test['chi2']:.2f}$, $p={test['p']:.3f}$.}}
\label{{tab:solvers}}
\footnotesize
\setlength{{\tabcolsep}}{{3pt}}
\begin{{tabular}}{{@{{}}lrrrrrr@{{}}}}
\toprule
 & \multicolumn{{2}}{{c}}{{SCIP}} & \multicolumn{{2}}{{c}}{{CBC}} & \multicolumn{{2}}{{c}}{{HiGHS}} \\
\cmidrule(lr){{2-3}}\cmidrule(lr){{4-5}}\cmidrule(lr){{6-7}}
Inst. & Obj. & Time & Obj. & Time & Obj. & Time \\
\midrule
{chr(10).join(lines)}
\midrule
Mean rank & {rank_row} \\
\bottomrule
\end{{tabular}}
\end{{table}}
""")
    return test


def table_metaheuristics(data):
    lines = []
    for inst in INSTANCES:
        means = {l: mean_obj(data[l][inst]) for l in METAHEURISTICS}
        best = min(means.values())
        cells = []
        for l in METAHEURISTICS:
            text = f"{means[l]:.1f}\\,{{\\scriptsize$\\pm${sd_obj(data[l][inst]):.1f}}}"
            cells.append(f"\\textbf{{{text}}}" if means[l] == best else text)
        milp = min(mean_obj(data[l][inst]) for l in SOLVERS)
        lines.append(f"{inst} & " + " & ".join(cells) + f" & {milp:.0f}" + r" \\")
    rank = ranks(data, METAHEURISTICS)
    rank_row = " & ".join(f"{rank[l]:.2f}" for l in METAHEURISTICS)
    write("tab_metaheuristics.tex", rf"""% Generado por make_assets.py: no editar a mano.
\begin{{table}}[t]
\centering
\caption{{Metaheuristic comparison: mean $\pm$ standard deviation of the objective over
10 runs of 120\,s per instance (same seeds for every method). Last column: best MILP
objective within 120\,s, for reference. Lower is better; best metaheuristic in bold.}}
\label{{tab:metaheuristics}}
\footnotesize
\setlength{{\tabcolsep}}{{2.5pt}}
\begin{{tabular}}{{@{{}}lrrrrr@{{}}}}
\toprule
Inst. & VNS-Tabu & LS & GA & RS & MILP \\
\midrule
{chr(10).join(lines)}
\midrule
Mean rank & {rank_row} & \\
\bottomrule
\end{{tabular}}
\end{{table}}
""")


def table_tests(data, solver_test):
    meta = friedman_holm(data, METAHEURISTICS, per_run=True)
    duel = friedman_holm(data, ["VNS-Tabu", "MILP (CBC)"], per_run=False)
    short = {"MILP (SCIP)": "SCIP", "MILP (CBC)": "CBC", "MILP (HiGHS)": "HiGHS",
             "VNS-Tabu": "VNS", "LS": "LS", "GA": "GA", "RS": "RS"}
    rows = []

    def block(title, test, blocks):
        rows.append(f"\\multicolumn{{4}}{{@{{}}l}}{{\\emph{{{title}}} (blocks: {blocks}, $n={test['n']}$)}} \\\\")
        if test["chi2"] == test["chi2"]:
            rows.append(f"\\quad Friedman, all & $\\chi^2={test['chi2']:.1f}$ & {fmt_p(test['p'])} & "
                        f"{'yes' if test['p'] < 0.05 else 'no'} \\\\")
        for label, raw, adj in test["pairs"]:
            rows.append(f"\\quad {short[test['best']]} vs {short[label]} & Wilcoxon & "
                        + fmt_p(adj, r"p_{\mathrm{H}}") + f" & {'yes' if adj < 0.05 else 'no'} \\\\")

    block("Metaheuristics", meta, "instance $\\times$ run")
    block("MILP solvers", solver_test, "instance")
    block("VNS-Tabu vs best MILP solver", duel, "instance")
    write("tab_tests.tex", r"""% Generado por make_assets.py: no editar a mano.
\begin{table}[t]
\centering
\caption{Non-parametric paired tests ($\alpha=0.05$). Friedman compares all configurations;
Wilcoxon signed-rank compares the best mean-ranked one with each other one;
$p_{\mathrm{H}}$: Holm-adjusted $p$-value. Failed runs are ranked last.}
\label{tab:tests}
\footnotesize
\setlength{\tabcolsep}{4pt}
\begin{tabular}{@{}lllc@{}}
\toprule
Comparison & Test & $p$-value & Sig. \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
""")


def table_sensitivity():
    records = load(SENSITIVITY)
    groups = defaultdict(list)
    for r in records:
        groups[(r["method"], r["config"], r["instance"][:2])].append(r)
    configs = {
        "vns_tabu": [("cand_low", "$c=100$"), ("default", "$c=200$"), ("cand_high", "$c=400$")],
        "metaheuristic": [("swap_low", "$p_s=0.25$"), ("default", "$p_s=0.50$"),
                          ("swap_high", "$p_s=0.75$")],
    }
    names = {"vns_tabu": "VNS-Tabu (candidates $c$)", "metaheuristic": "LS (swap prob. $p_s$)"}
    lines = []
    for method, options in configs.items():
        rows = []
        for inst in ("01", "06"):
            for rep in range(3):
                rows.append([objective(next(r for r in groups[(method, c, inst)] if r["repetition"] == rep))
                             for c, _ in options])
        chi2, p = stats.friedmanchisquare(*zip(*rows))
        lines.append(f"\\multicolumn{{4}}{{@{{}}l}}{{\\emph{{{names[method]}}}; Friedman $n=6$, "
                     f"$p={p:.3f}$}} \\\\")
        for config, label in options:
            cells = []
            for inst in ("01", "06"):
                runs = groups[(method, config, inst)]
                cells.append(f"{mean_obj(runs):.1f} $\\pm$ {sd_obj(runs):.1f}")
            mark = " (default)" if config == "default" else ""
            lines.append(f"\\quad {label}{mark} & " + " & ".join(cells) + r" \\")
    write("tab_sensitivity.tex", r"""% Generado por make_assets.py: no editar a mano.
\begin{table}[t]
\centering
\caption{One-factor sensitivity analysis: mean $\pm$ standard deviation of the objective
over 3 runs of 120\,s on instances 01 and 06.}
\label{tab:sensitivity}
\footnotesize
\begin{tabular}{@{}lrr@{}}
\toprule
Configuration & Instance 01 & Instance 06 \\
\midrule
""" + "\n".join(lines).replace("\\multicolumn{4}", "\\multicolumn{3}") + r"""
\bottomrule
\end{tabular}
\end{table}
""")


def table_tuning():
    """Selección de operadores y búsqueda aleatoria de la VNS (experiments_metaheuristic --stage tuning)."""
    path = ROOT / "experimentos" / "resultados_tuning_vns.jsonl"
    if not path.is_file():
        print("  (sin resultados_tuning_vns.jsonl: se omite tab_tuning)")
        return
    records = [r for r in load(path) if r["method"] == "vns_tabu"]
    data = defaultdict(lambda: defaultdict(list))
    params = {}
    for r in records:
        data[r["config"]][r["instance"][:2]].append(r)
        params[r["config"]] = r["params"]
    instances = sorted({i for per in data.values() for i in per})
    complete = [c for c in data if all(len(data[c][i]) == 3 for i in instances)]
    if len(complete) < 3:
        print("  (tuning incompleto: se omite tab_tuning)")
        return
    sub = {c: data[c] for c in complete}
    # Rango medio y pruebas sobre bloques (instancia, repetición).
    rows = []
    for inst in instances:
        for rep in range(3):
            rows.append([objective(next(r for r in sub[c][inst] if r["repetition"] == rep)) for c in complete])
    rows = finite(rows)
    mean_rank = {c: statistics.fmean(stats.rankdata(row)[k] for row in rows) for k, c in enumerate(complete)}
    chi2, p = stats.friedmanchisquare(*zip(*rows))
    best = min(complete, key=mean_rank.get)
    cols = dict(zip(complete, zip(*rows)))
    raw = sorted(((c, 1.0 if cols[c] == cols[best] else stats.wilcoxon(cols[best], cols[c]).pvalue)
                  for c in complete if c != best), key=lambda t: t[1])
    holm, running = {}, 0.0
    for k, (c, pv) in enumerate(raw):
        running = max(running, min(1.0, (len(raw) - k) * pv))
        holm[c] = running
    short = {"cand_size": "c", "ls_patience": "pat", "tenure_min": "t_{min}", "tenure_max": "t_{max}",
             "shake_moves": "sh", "restart_after": "rst", "kick_moves": "kick"}

    def describe(config):
        values = params[config]
        if not values:
            return "default"
        if "neighborhood_weights" in values:
            w = ",".join(f"{x:g}" for x in values["neighborhood_weights"])
            return f"weights ({w})"
        return ", ".join(f"${short.get(k, k)}={v}$" for k, v in values.items())

    lines = []
    for c in sorted(complete, key=mean_rank.get):
        means = " & ".join(f"{mean_obj(sub[c][i]):.1f}" for i in instances)
        p_text = "--" if c == best else fmt_p(holm[c], r"p_{\mathrm{H}}").replace("$", "")
        p_text = p_text if c == best else f"${p_text.split('=')[1]}$"
        name = c.replace("_", r"\_")
        lines.append(f"\\texttt{{{name}}} & {describe(c)} & {means} & {mean_rank[c]:.2f} & {p_text} \\\\")
    header = " & ".join(instances)
    write("tab_tuning.tex", rf"""% Generado por make_assets.py: no editar a mano.
\begin{{table*}}[t]
\centering
\caption{{Tuning of VNS-Tabu: operator selection (neighbourhood weights for cell, swap\_day,
row\_swap, block\_swap) and random search of hyperparameters ($c$: candidates, pat: tabu
patience, $t$: tenure range, sh: shaking moves, rst: cycles before restart, kick: restart
moves). Mean objective over 3 runs of 120\,s on instances {' and '.join(instances)}; mean rank over
the {len(rows)} paired blocks. Friedman: $\chi^2={chi2:.1f}$, {fmt_p(p)}. Last column:
Wilcoxon of the best configuration against each other one, Holm-adjusted.}}
\label{{tab:tuning}}
\footnotesize
\begin{{tabular}}{{@{{}}llrrrr@{{}}}}
\toprule
Config. & Parameters & {header} & Mean rank & $p_{{\mathrm{{H}}}}$ \\
\midrule
{chr(10).join(lines)}
\bottomrule
\end{{tabular}}
\end{{table*}}
""")


# ----------------------------------------------------------------------
# Figuras
# ----------------------------------------------------------------------
def save(fig, name):
    fig.savefig(FIGURES / name)
    fig.savefig(FIGURES / name.replace(".pdf", ".png"), dpi=300)  # para el informe en Word
    preview = os.environ.get("PREVIEW_DIR")  # copia PNG opcional para revisar las figuras
    if preview:
        fig.savefig(Path(preview) / name.replace(".pdf", ".png"), dpi=220)
    plt.close(fig)
    print("  figures/" + name)


def figure_rpd(data):
    """RPD frente a la mejor solución conocida, por instancia y metaheurística."""
    best_known = {inst: min(objective(r) for l in data for r in data[l][inst]) for inst in INSTANCES}
    fig, ax = plt.subplots(figsize=(COLUMN, 2.5))
    width = 0.19
    for k, label in enumerate(METAHEURISTICS):
        positions = [i + (k - 1.5) * width for i in range(len(INSTANCES))]
        values = [[100 * (objective(r) - best_known[i]) / best_known[i] for r in data[label][i]]
                  for i in INSTANCES]
        box = ax.boxplot(values, positions=positions, widths=width * 0.8, patch_artist=True,
                         showfliers=True, flierprops={"markersize": 2, "markeredgecolor": COLOR[label]},
                         medianprops={"color": INK, "linewidth": 0.9},
                         whiskerprops={"color": COLOR[label]}, capprops={"color": COLOR[label]})
        for patch in box["boxes"]:
            patch.set(facecolor=COLOR[label], edgecolor=COLOR[label])
        ax.plot([], [], "s", color=COLOR[label], label=label)
    milp = [100 * (min(mean_obj(data[l][i]) for l in SOLVERS) - best_known[i]) / best_known[i]
            for i in INSTANCES]
    ax.plot(range(len(INSTANCES)), milp, linestyle="none", marker="x", markersize=5,
            color=COLOR["MILP (CBC)"], label="Best MILP (120 s)")
    ax.set_yscale("symlog", linthresh=1)
    ax.set_xticks(range(len(INSTANCES)), INSTANCES)
    ax.set_xlabel("Instance")
    ax.set_ylabel("RPD to best known (%)")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=3, loc="lower left", frameon=False, bbox_to_anchor=(0, 1.0), columnspacing=1.0,
              handletextpad=0.3)
    save(fig, "fig_rpd.pdf")


def figure_penalties(data):
    """Composición media de la penalización de la VNS por instancia (componentes pequeñas en 'Other')."""
    label = "VNS-Tabu"
    means = {inst: {p: statistics.fmean(r["penalties"][p] for r in data[label][inst]) for p in PENALTIES}
             for inst in INSTANCES}
    totals = {p: sum(m[p] for m in means.values()) for p in PENALTIES}
    main = sorted(PENALTIES, key=totals.get, reverse=True)[:4]
    names = {"demand": "Demand (S1)", "assignments": "Assignments (S2)",
             "working_streaks": "Working streaks (S3)", "free_streaks": "Free streaks (S4)",
             "complete_weekends": "Complete weekends (S5)", "same_shift_weekends": "Same-shift weekend (S6)",
             "unwanted_patterns": "Patterns (S7)", "days_off": "Days off (S8)", "shift_off": "Shift off (S9)"}
    palette = ["#257de0", "#f47230", "#00b894", "#f2a600"]
    fig, ax = plt.subplots(figsize=(COLUMN, 2.0))
    left = [0.0] * len(INSTANCES)
    y = list(range(len(INSTANCES)))[::-1]
    segments = [(names[p], [means[i][p] for i in INSTANCES], palette[k]) for k, p in enumerate(main)]
    other = [sum(means[i][p] for p in PENALTIES if p not in main) for i in INSTANCES]
    segments.append(("Other (" + ", ".join(names[p].split("(")[1][:-1] for p in PENALTIES
                                             if p not in main) + ")", other, "#9c9c9c"))
    for name, values, color in segments:
        ax.barh(y, values, left=left, color=color, edgecolor="white", linewidth=0.8, height=0.7, label=name)
        left = [a + b for a, b in zip(left, values)]
    for yy, total in zip(y, left):
        ax.text(total + 3, yy, f"{total:.0f}", va="center", fontsize=6.5, color=INK)
    ax.set_yticks(y, INSTANCES)
    ax.set_ylabel("Instance")
    ax.set_xlabel("Mean penalty of VNS-Tabu (10 runs)")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(left) * 1.12)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=2, frameon=False)
    save(fig, "fig_penalties.pdf")


def figure_convergence(data):
    if not CONVERGENCE.is_file():
        print("  (sin data/convergence.json: ejecutar convergence.py para fig_convergence.pdf)")
        return
    traces = json.loads(CONVERGENCE.read_text(encoding="utf-8"))
    fig, axes = plt.subplots(2, 1, figsize=(COLUMN, 3.1), sharex=True)
    for ax, inst in zip(axes, ("01", "06")):
        for label, key in (("VNS-Tabu", "VNS-Tabu"), ("LS", "Local search"), ("GA", "Genetic (baseline)")):
            trace = traces.get(f"{key}|{inst}.json")
            if not trace or not trace["points"]:
                continue
            t, v = zip(*trace["points"])
            ax.step(t, v, where="post", color=COLOR[label], linewidth=1.4, label=label)
        milp = min(mean_obj(data[l][inst]) for l in SOLVERS)
        ax.axhline(milp, color=INK, linestyle="--", linewidth=0.9, label="Best MILP at 120 s")
        ax.set_ylabel("Best penalty")
        ax.text(0.98, 0.92, f"Instance {inst}", transform=ax.transAxes, ha="right", va="top", color=INK)
    axes[-1].set_xlabel("Time (s)")
    axes[-1].set_xlim(0, 120)
    axes[0].legend(ncol=4, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.12), handlelength=1.5,
                   columnspacing=1.0)
    save(fig, "fig_convergence.pdf")


def figure_neighbourhoods():
    """Esquema de los cuatro vecindarios sobre un fragmento de horario (4 enfermeras x 7 días)."""
    roster = [list("ELDN-EE"), list("D-LLN--"), list("NNE-DDL"), list("-EDD-LN")]
    moves = [
        ("(a) cell", [(1, 2)], {(1, 2): "N"}, []),
        ("(b) swap_day", [(0, 3), (2, 3)], {(0, 3): "-", (2, 3): "N"},
         [((0, 3), (2, 3))]),
        ("(c) row_swap", [(3, 1), (3, 4)], {(3, 1): "-", (3, 4): "E"},
         [((3, 1), (3, 4))]),
        ("(d) block_swap", [(0, d) for d in (1, 2, 3)] + [(1, d) for d in (1, 2, 3)],
         {(0, 1): "-", (0, 2): "L", (0, 3): "L", (1, 1): "L", (1, 2): "D", (1, 3): "N"}, []),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(COLUMN, 2.7))
    axes = axes.ravel()
    for ax, (title, cells, after, arrows) in zip(axes, moves):
        ax.set_axis_off()
        ax.set_xlim(-0.6, 7)
        ax.set_ylim(-0.2, 4.5)
        ax.set_title(title, fontsize=7, color=INK, loc="left")
        for n, row in enumerate(roster):
            y = 3 - n
            ax.text(-0.35, y + 0.45, f"n{n + 1}", ha="center", va="center", fontsize=6, color=INK2)
            for d, shift in enumerate(row):
                changed = (n, d) in cells
                ax.add_patch(Rectangle((d, y), 0.92, 0.9, facecolor="#cce3fd" if changed else "#f4f4f4",
                                       edgecolor="#257de0" if changed else "white", linewidth=0.8))
                text = shift if not changed else f"{shift}→{after[(n, d)]}"
                ax.text(d + 0.46, y + 0.45, text.replace("-", "·"), ha="center", va="center",
                        fontsize=5.2 if changed else 6, color=INK)
        for (n1, d1), (n2, d2) in arrows:
            ax.add_patch(FancyArrowPatch((d1 + 0.46, 3 - n1 + 0.1 if n1 != n2 else 3 - n1),
                                         (d2 + 0.46, 3 - n2 + 0.8 if n1 != n2 else 3 - n2),
                                         arrowstyle="<->", mutation_scale=6, color="#257de0",
                                         connectionstyle="arc3,rad=-0.35", linewidth=0.8))
        if "block" in title:
            ax.add_patch(Rectangle((0.95, 1.95), 2.97, 1.95, fill=False, edgecolor="#257de0",
                                   linewidth=0.9, linestyle="--"))
    for ax in axes:
        for d in range(7):
            ax.text(d + 0.46, 4.1, "MTWTFSS"[d], ha="center", fontsize=6, color=INK2)
    save(fig, "fig_neighbourhoods.pdf")


FIGURE_SNIPPETS = {
    "fig_neighbourhoods": ("figure", r"\columnwidth",
        r"The four neighbourhoods of VNS-Tabu on a fragment of a roster (rows: nurses; columns: days; "
        r"$\cdot$ = OFF). Highlighted cells change: (a) one nurse--day takes another compatible shift or OFF; "
        r"(b) two nurses exchange their assignments on the same day; (c) one nurse exchanges the assignments of two days; "
        r"(d) two nurses exchange a block of consecutive days. Every move is evaluated incrementally and "
        r"rejected if it leaves a shift without a qualified nurse."),
    "fig_rpd": ("figure", r"\columnwidth",
        r"Relative percentage deviation (RPD) from the best known objective of each instance over 10 runs "
        r"of 120\,s (symmetric log scale). Crosses: best MILP objective within 120\,s."),
    "fig_penalties": ("figure", r"\columnwidth",
        r"Composition of the mean penalty of VNS-Tabu per instance (10 runs). Families with small "
        r"contributions are grouped as Other."),
    "fig_convergence": ("figure", r"\columnwidth",
        r"Best penalty found over time in one run per method (seed of repetition 0) on a small (01) and "
        r"a large (06) instance. Dashed line: best MILP objective after 120\,s."),
}


def write_figure_snippets():
    for name, (env, width, caption) in FIGURE_SNIPPETS.items():
        (FIGURES / f"{name}.tex").write_text(
            f"% Generado por make_assets.py: no editar a mano.\n\\begin{{{env}}}[t]\n\\centering\n"
            f"\\includegraphics[width={width}]{{figures/{name}}}\n\\caption{{{caption}}}\n"
            f"\\label{{fig:{name[4:]}}}\n\\end{{{env}}}\n", encoding="utf-8")
        print(f"  figures/{name}.tex")


def main():
    TABLES.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    data = by_label(load(BENCHMARK))
    print("Tablas:")
    table_instances()
    table_notation()
    solver_test = table_solvers(data)
    table_metaheuristics(data)
    table_tests(data, solver_test)
    table_sensitivity()
    table_tuning()
    print("Figuras:")
    figure_rpd(data)
    figure_penalties(data)
    figure_neighbourhoods()
    figure_convergence(data)
    write_figure_snippets()


if __name__ == "__main__":
    main()
