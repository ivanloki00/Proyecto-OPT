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
        ("Instances and size of the MILP model. HN: head nurses; Req.: requests;",
         "Instancias y tamaño del modelo MILP. HN: jefas de enfermería; Pet.: peticiones;"),
        ("$|x_{nds}|$: number of assignment variables $x_{nds}$.", "$|x_{nds}|$: número de variables de asignación $x_{nds}$."),
        ("Inst. & Nurses & HN & Patterns & Req. & $|x_{nds}|$ & Variables & Constraints",
         "Inst. & Enf. & HN & Patrones & Pet. & $|x_{nds}|$ & Variables & Restricciones"),
    ],
    "tab_notation.tex": [
        ("Notation of the MILP model.", "Notación del modelo MILP."),
        ("Symbol & Meaning", "Símbolo & Significado"),
        (r"\emph{Sets}", r"\emph{Conjuntos}"),
        ("nurses, days", "enfermeras, días"),
        ("shift types", "tipos de turno"),
        ("shifts nurse $n$ is qualified for", "turnos para los que $n$ está cualificada"),
        ("weekends $(s,u)$ (Saturday, Sunday)", "fines de semana $(s,u)$ (sábado, domingo)"),
        ("unwanted patterns of nurse $n$", "patrones no deseados de $n$"),
        ("day-off and shift-off requests of $n$", "peticiones de día y de turno libre de $n$"),
        (r"\emph{Parameters}", r"\emph{Parámetros}"),
        ("preferred number of nurses on $(d,s)$", "enfermeras preferidas en $(d,s)$"),
        ("min./max. assignments of nurse $n$", "mín./máx. de asignaciones de $n$"),
        ("min./max. consecutive working days", "mín./máx. de días de trabajo seguidos"),
        ("min./max. consecutive free days", "mín./máx. de días libres seguidos"),
        ("1 if $n$ wants complete weekends", "1 si $n$ quiere fines de semana completos"),
        ("1 if $n$ wants the same shift Sat.\ and Sun.", "1 si $n$ quiere el mismo turno sábado y domingo"),
        (r"\emph{Decision variables}", r"\emph{Variables de decisión}"),
        ("$n$ works shift $s$ on day $d$", "$n$ trabaja el turno $s$ el día $d$"),
        ("deviation from preferred demand (S1)", "desviación de la demanda preferida (S1)"),
        ("deviation from the assignment range (S2)", "desviación del rango de asignaciones (S2)"),
        ("short streak, long-streak window (S3--S4)", "racha corta, ventana de racha larga (S3--S4)"),
        ("incomplete weekend (S5)", "fin de semana incompleto (S5)"),
        ("different shifts on a weekend (S6)", "turnos distintos en un fin de semana (S6)"),
        ("occurrence of an unwanted pattern (S7)", "aparición de un patrón no deseado (S7)"),
        (r"\emph{Auxiliary expressions}", r"\emph{Expresiones auxiliares}"),
        ("1 if $n$ works on day $d$", "1 si $n$ trabaja el día $d$"),
        ("nurses covering $(d,s)$", "enfermeras que cubren $(d,s)$"),
        ("AND indicator,", "indicador AND,"),
    ],
    "tab_milp_solvers.tex": [
        ("MILP solvers: mean objective and time (s) over 3 runs.",
         "Solvers MILP: objetivo y tiempo (s) medios en 3 ejecuciones."),
        ("proven optimum", "óptimo demostrado"),
        (" of ", " de "),
        ("runs over the limit", "ejecuciones fuera de tiempo"),
        ("Inst. & Obj. & Time & Obj. & Time & Obj. & Time", "Inst. & Obj. & Tiempo & Obj. & Tiempo & Obj. & Tiempo"),
        ("Mean rank", "Rango medio"),
    ],
    "tab_metaheuristics.tex": [
        ("Mean $\\pm$ standard deviation over 10 runs; MILP: best solver.",
         "Media $\\pm$ desviación típica en 10 ejecuciones; MILP: mejor solver."),
        ("Mean rank", "Rango medio"),
    ],
    "tab_tests.tex": [
        ("Paired tests, one block per instance", "Pruebas pareadas, un bloque por instancia"),
        ("Comparison & Test & $p$-value & Sig.", "Comparación & Prueba & Valor $p$ & Sig."),
        (r"\emph{Metaheuristics} (blocks: instance,", r"\emph{Metaheurísticas} (bloques: instancia,"),
        (r"\emph{MILP solvers} (blocks: instance,", r"\emph{Solvers MILP} (bloques: instancia,"),
        (r"\emph{VNS-Tabu vs best MILP solver} (blocks: instance,", r"\emph{VNS-Tabu vs mejor solver MILP} (bloques: instancia,"),
        ("Friedman, all", "Friedman, todas"),
        ("& yes", "& sí"),
    ],
    "tab_sensitivity.tex": [
        ("One-factor sensitivity: mean $\\pm$ standard deviation over 3 runs.",
         "Sensibilidad de un factor: media $\\pm$ desviación típica en 3 ejecuciones."),
        ("Configuration & Instance 01 & Instance 06", "Configuración & Instancia 01 & Instancia 06"),
        ("(candidates $c$)", "(candidatos $c$)"),
        ("(swap prob. $p_s$)", "(prob. de intercambio $p_s$)"),
        ("(default)", "(por defecto)"),
    ],
    "tab_tuning.tex": [
        ("Tuning of VNS-Tabu: mean objective over 3 runs per instance, best first.",
         "Ajuste de VNS-Tabu: objetivo medio en 3 ejecuciones por instancia, de mejor a peor."),
        ("$c$: candidates; pat: tabu patience; $t$: tenure range; sh: shaking moves; rst: cycles before",
         "$c$: candidatos; pat: paciencia tabú; $t$: duración tabú; sh: movimientos de agitación; rst: ciclos antes de"),
        ("restart; kick: restart moves.", "reiniciar; kick: movimientos del reinicio."),
        ("Config. & Parameters &", "Config. & Parámetros &"),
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
    "MILP at 120 s": "MILP a los 120 s",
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
        r"Los cuatro vecindarios sobre un fragmento de horario (filas: enfermeras; columnas: días; "
        r"$\cdot$ = OFF). Cambian las celdas resaltadas.",
    "fig_rpd":
        r"Desviación respecto al mejor objetivo conocido en 10 ejecuciones (escala logarítmica). "
        r"Aspas: mejor MILP.",
    "fig_penalties":
        r"Penalización media de VNS-Tabu por familia (10 ejecuciones).",
    "fig_convergence":
        r"Mejor penalización frente al tiempo: media de 5 ejecuciones (línea) y rango (banda), escala "
        r"logarítmica. Discontinua: valor final del MILP a los 120\,s, no su evolución.",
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
