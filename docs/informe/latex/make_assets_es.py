"""Versión en español de las tablas y figuras del informe (para main_es.tex).

    python docs/informe/latex/make_assets_es.py

Reutiliza make_assets.py sin modificarlo: ejecuta los mismos cálculos sobre los mismos
resultados y traduce los textos al escribir. Salida en tables/es/ y figures/es/.
Si cambia un texto de make_assets.py y su traducción deja de encontrarse, se avisa por
pantalla (la frase quedaría en inglés).
"""

import re
from pathlib import Path

import matplotlib.text

import make_assets as ma

TABLES_ES = ma.TABLES / "es"
FIGURES_ES = ma.FIGURES / "es"

# ----------------------------------------------------------------------
# Tablas: sustituciones de frases (los espacios y saltos de línea son flexibles).
# ----------------------------------------------------------------------
TABLE_PHRASES = {
    "tab_instances.tex": [
        ("Instances (28 days, 5 shift types, 2 skills; total preferred demand",
         "Instancias (28 días, 5 tipos de turno, 2 habilidades; demanda preferida total"),
        (" or ", " o "),
        (") and size of the MILP model. HN: nurses with the HeadNurse skill;",
         ") y tamaño del modelo MILP. HN: enfermeras con la habilidad HeadNurse;"),
        ("Req.: day-off plus shift-off requests; $|x|$: assignment variables (only qualified pairs).",
         "Pet.: peticiones de día libre y de turno libre; $|x|$: variables de asignación (solo pares cualificados)."),
        ("Building the model takes", "Construir el modelo cuesta"),
        ("Inst. & Nurses & HN & Patterns & Req. & $|x|$ & Variables & Constraints",
         "Inst. & Enf. & HN & Patrones & Pet. & $|x|$ & Variables & Restricciones"),
    ],
    "tab_notation.tex": [
        ("Notation of the MILP model.", "Notación del modelo MILP."),
        ("Symbol & Meaning", "Símbolo & Significado"),
        (r"\emph{Sets}", r"\emph{Conjuntos}"),
        ("nurses, days", "enfermeras, días"),
        ("shift types", "tipos de turno"),
        ("shifts whose required skill nurse $n$ has", "turnos cuya habilidad requerida tiene la enfermera $n$"),
        ("weekends $(s,u)$: Saturday", "fines de semana $(s,u)$: sábado"),
        (", Sunday", ", domingo"),
        ("unwanted patterns of nurse $n$ (sequences of shifts or OFF)",
         "patrones no deseados de la enfermera $n$ (secuencias de turnos u OFF)"),
        ("day-off requests $d$ and shift-off requests $(d,p)$ of nurse $n$",
         "peticiones de día libre $d$ y de turno libre $(d,p)$ de la enfermera $n$"),
        (r"\emph{Parameters}", r"\emph{Parámetros}"),
        ("preferred number of nurses on shift $s$, day $d$",
         "número preferido de enfermeras en el turno $s$ del día $d$"),
        ("minimum and maximum assignments of nurse $n$", "mínimo y máximo de asignaciones de la enfermera $n$"),
        ("minimum and maximum consecutive working days", "mínimo y máximo de días de trabajo seguidos"),
        ("minimum and maximum consecutive free days", "mínimo y máximo de días libres seguidos"),
        ("1 if nurse $n$ wants complete weekends / the same shift on both days",
         "1 si la enfermera $n$ quiere fines de semana completos / el mismo turno los dos días"),
        (r"\emph{Decision variables}", r"\emph{Variables de decisión}"),
        ("nurse $n$ works shift $s\\in S_n$ on day $d$", "la enfermera $n$ trabaja el turno $s\\in S_n$ el día $d$"),
        ("deviation from preferred demand (S1)", "desviación respecto a la demanda preferida (S1)"),
        ("deviation from the assignment range (S2)", "desviación respecto al rango de asignaciones (S2)"),
        ("short-run and excess-window indicators (S3--S4)",
         "indicadores de racha corta y de ventana de exceso (S3--S4)"),
        ("incomplete weekend (S5), different weekend shifts (S6)",
         "fin de semana incompleto (S5), turnos distintos en el fin de semana (S6)"),
        ("occurrence of an unwanted pattern (S7)", "aparición de un patrón no deseado (S7)"),
        (r"\emph{Auxiliary expressions}", r"\emph{Expresiones auxiliares}"),
        ("1 if nurse $n$ works on day $d$", "1 si la enfermera $n$ trabaja el día $d$"),
        ("nurses covering shift $s$ on day $d$", "enfermeras que cubren el turno $s$ el día $d$"),
        ("AND indicator:", "indicador AND:"),
    ],
    "tab_milp_solvers.tex": [
        ("MILP solver selection: mean objective over 3 runs of 120\\,s and mean wall time (s).",
         "Selección del solver MILP: objetivo medio en 3 ejecuciones de 120\\,s y tiempo real medio (s)."),
        ("optimality proven", "optimalidad demostrada"),
        ("scored", "puntuado"),
        (" on ", " en "),
        (" of ", " de "),
        ("runs exceeded", "ejecuciones superó"),
        ("(the others returned", "(las demás devolvieron"),
        ("Friedman test (blocks = instances,", "Prueba de Friedman (bloques = instancias,"),
        ("Inst. & Obj. & Time & Obj. & Time & Obj. & Time", "Inst. & Obj. & Tiempo & Obj. & Tiempo & Obj. & Tiempo"),
        ("Mean rank", "Rango medio"),
    ],
    "tab_metaheuristics.tex": [
        ("Metaheuristic comparison: mean $\\pm$ standard deviation of the objective over",
         "Comparación de metaheurísticas: media $\\pm$ desviación típica del objetivo en"),
        ("runs of 120\\,s per instance (same seeds for every method). Last column: best MILP",
         "ejecuciones de 120\\,s por instancia (mismas semillas para todos los métodos). Última columna: mejor"),
        ("objective within 120\\,s, for reference. Lower is better; best metaheuristic in bold.",
         "objetivo del MILP en 120\\,s, como referencia. Menor es mejor; la mejor metaheurística, en negrita."),
        ("Mean rank", "Rango medio"),
    ],
    "tab_tests.tex": [
        ("Non-parametric paired tests", "Pruebas no paramétricas pareadas"),
        ("Friedman compares all configurations;", "Friedman compara todas las configuraciones;"),
        ("Wilcoxon signed-rank compares the best mean-ranked one with each other one;",
         "Wilcoxon de rangos con signo compara la de mejor rango medio con cada una de las demás;"),
        ("Holm-adjusted $p$-value. Failed runs are ranked last.",
         "valor $p$ ajustado por Holm. Las ejecuciones fallidas reciben el peor rango."),
        ("Comparison & Test & $p$-value & Sig.", "Comparación & Prueba & Valor $p$ & Sig."),
        (r"\emph{Metaheuristics} (blocks: instance $\times$ run,", r"\emph{Metaheurísticas} (bloques: instancia $\times$ ejecución,"),
        (r"\emph{MILP solvers} (blocks: instance,", r"\emph{Solvers MILP} (bloques: instancia,"),
        (r"\emph{VNS-Tabu vs best MILP solver} (blocks: instance,", r"\emph{VNS-Tabu vs mejor solver MILP} (bloques: instancia,"),
        ("Friedman, all", "Friedman, todas"),
        ("& yes", "& sí"),
    ],
    "tab_sensitivity.tex": [
        ("One-factor sensitivity analysis: mean $\\pm$ standard deviation of the objective",
         "Análisis de sensibilidad de un factor: media $\\pm$ desviación típica del objetivo"),
        ("over 3 runs of 120\\,s on instances 01 and 06.", "en 3 ejecuciones de 120\\,s en las instancias 01 y 06."),
        ("Configuration & Instance 01 & Instance 06", "Configuración & Instancia 01 & Instancia 06"),
        ("(candidates $c$)", "(candidatos $c$)"),
        ("(swap prob. $p_s$)", "(prob. de intercambio $p_s$)"),
        ("(default)", "(por defecto)"),
    ],
    "tab_tuning.tex": [
        ("Tuning of VNS-Tabu: operator selection (neighbourhood weights for cell, swap\\_day,",
         "Ajuste de VNS-Tabu: selección de operadores (pesos de los vecindarios cell, swap\\_day,"),
        ("row\\_swap, block\\_swap) and random search of hyperparameters ($c$: candidates, pat: tabu",
         "row\\_swap, block\\_swap) y búsqueda aleatoria de hiperparámetros ($c$: candidatos, pat: paciencia"),
        ("patience, $t$: tenure range, sh: shaking moves, rst: cycles before restart, kick: restart",
         "tabú, $t$: rango de permanencia tabú, sh: movimientos de agitación, rst: ciclos antes de reiniciar, kick: movimientos"),
        ("moves). Mean objective over 3 runs of 120\\,s on instances",
         "del reinicio). Objetivo medio en 3 ejecuciones de 120\\,s en las instancias"),
        (" and ", " y "),
        ("; mean rank over the", "; rango medio sobre los"),
        ("paired blocks.", "bloques pareados."),
        ("Last column:", "Última columna:"),
        ("Wilcoxon of the best configuration against each other one, Holm-adjusted.",
         "Wilcoxon de la mejor configuración frente a cada una de las demás, ajustado por Holm."),
        ("Config. & Parameters &", "Config. & Parámetros &"),
        ("Mean rank", "Rango medio"),
        ("& default &", "& por defecto &"),
        ("& weights (", "& pesos ("),
    ],
}


def phrase_pattern(text):
    """Frase con espacios flexibles; un espacio al principio o al final exige separación de palabra."""
    core = r"\s+".join(re.escape(part) for part in text.split())
    return re.compile((r"(?<=\s)" if text[0].isspace() else "") + core + (r"(?=\s)" if text[-1].isspace() else ""))


def translate_table(name, text):
    for old, new in TABLE_PHRASES.get(name, []):
        pattern = phrase_pattern(old)
        if not pattern.search(text):
            print(f"  AVISO: '{old[:50]}' no aparece en {name}; revisar la traducción")
        text = pattern.sub(lambda _: new.strip() if old.strip() != old else new, text)
    text = re.sub(r"(\d)\{,\}(\d)", r"\1\\,\2", text)  # separador de miles: 5{,}656 -> 5\,656
    if name == "tab_instances.tex":  # mismo tiempo de construcción que la versión en inglés
        english = (ma.HERE / "tables" / name).read_text(encoding="utf-8")
        measured = re.search(r"takes\s+([\d.]+--[\d.]+)", english)
        if measured:
            text = re.sub(r"(cuesta\s+)[\d.]+--[\d.]+", lambda m: m.group(1) + measured.group(1), text)
    return text.replace("make_assets.py", "make_assets_es.py")


def write_es(name, text):
    if not (ma.HERE / "tables" / name).exists():  # p. ej. tab_tuning mientras el ajuste sigue en marcha
        print(f"  (no existe tables/{name} en inglés: se omite la versión en español)")
        return
    (TABLES_ES / name).write_text(translate_table(name, text), encoding="utf-8")
    print("  tables/es/" + name)


# ----------------------------------------------------------------------
# Figuras: se traducen los textos de la figura justo antes de guardarla.
# ----------------------------------------------------------------------
FIGURE_TEXT = {
    "Instance": "Instancia", "RPD to best known (%)": "RPD respecto a la mejor conocida (%)",
    "Best MILP (120 s)": "Mejor MILP (120 s)", "Best MILP at 120 s": "Mejor MILP en 120 s",
    "Mean penalty of VNS-Tabu (10 runs)": "Penalización media de VNS-Tabu (10 ejecuciones)",
    "Demand (S1)": "Demanda (S1)", "Assignments (S2)": "Asignaciones (S2)",
    "Working streaks (S3)": "Rachas de trabajo (S3)", "Free streaks (S4)": "Rachas libres (S4)",
    "Complete weekends (S5)": "Fines de semana completos (S5)",
    "Same-shift weekend (S6)": "Mismo turno en fin de semana (S6)", "Patterns (S7)": "Patrones (S7)",
    "Days off (S8)": "Días libres (S8)", "Shift off (S9)": "Turnos libres (S9)",
    "Best penalty": "Mejor penalización", "Time (s)": "Tiempo (s)",
}
FIGURE_PREFIX = {"Other (": "Otras (", "Instance ": "Instancia "}
WEEKDAYS = "LMXJVSD"


def translate_figure(fig):
    day_labels = []
    for artist in fig.findobj(matplotlib.text.Text):
        text = artist.get_text()
        if text in FIGURE_TEXT:
            artist.set_text(FIGURE_TEXT[text])
        for old, new in FIGURE_PREFIX.items():
            if text.startswith(old):
                artist.set_text(new + text[len(old):])
        if len(text) == 1 and text in "MTWFS" and artist.get_position()[1] == 4.1:
            day_labels.append(artist)
    for artist in day_labels:  # iniciales de los días en el esquema de vecindarios
        artist.set_text(WEEKDAYS[round(artist.get_position()[0] - 0.46)])


original_save = ma.save


def save_es(fig, name):
    translate_figure(fig)
    original_save(fig, name)


FIGURE_CAPTIONS = {
    "fig_neighbourhoods":
        r"Los cuatro vecindarios de VNS-Tabu sobre un fragmento de horario (filas: enfermeras; columnas: "
        r"días; $\cdot$ = OFF). Las celdas resaltadas cambian: (a) una enfermera--día pasa a otro turno "
        r"compatible u OFF; (b) dos enfermeras intercambian sus asignaciones del mismo día; (c) una enfermera "
        r"intercambia las asignaciones de dos días; (d) dos enfermeras intercambian un bloque de días "
        r"consecutivos. Cada movimiento se evalúa de forma incremental y se rechaza si deja un turno sin "
        r"enfermera cualificada.",
    "fig_rpd":
        r"Desviación porcentual relativa (RPD) respecto al mejor objetivo conocido de cada instancia en 10 "
        r"ejecuciones de 120\,s (escala logarítmica simétrica). Aspas: mejor objetivo del MILP en 120\,s.",
    "fig_penalties":
        r"Composición de la penalización media de VNS-Tabu por instancia (10 ejecuciones). Las familias "
        r"con contribuciones pequeñas se agrupan en Otras.",
    "fig_convergence":
        r"Mejor penalización encontrada a lo largo del tiempo en una ejecución por método (semilla de la "
        r"repetición 0) en una instancia pequeña (01) y una grande (06). Línea discontinua: mejor objetivo "
        r"del MILP tras 120\,s.",
}


def main():
    TABLES_ES.mkdir(parents=True, exist_ok=True)
    FIGURES_ES.mkdir(parents=True, exist_ok=True)
    ma.TABLES, ma.FIGURES = TABLES_ES, FIGURES_ES
    ma.write = write_es
    ma.save = save_es
    ma.FIGURE_SNIPPETS = {name: (env, width, FIGURE_CAPTIONS[name])
                          for name, (env, width, _) in ma.FIGURE_SNIPPETS.items()}
    original_snippets = ma.write_figure_snippets

    def snippets_es():
        original_snippets()
        for name in ma.FIGURE_SNIPPETS:  # la ruta de la imagen pasa a figures/es/
            path = FIGURES_ES / f"{name}.tex"
            path.write_text(path.read_text(encoding="utf-8")
                            .replace(f"{{figures/{name}}}", f"{{figures/es/{name}}}")
                            .replace("make_assets.py", "make_assets_es.py"), encoding="utf-8")

    ma.write_figure_snippets = snippets_es
    ma.main()


if __name__ == "__main__":
    main()
