"""Utilidades compartidas por experiments_milp.py y experiments_metaheuristic.py.

Reutiliza el protocolo del equipo sin modificarlo:
- runner.run_one: ejecuta cada prueba en un proceso aparte con límite de tiempo
  de extremo a extremo (lectura + construcción + búsqueda + extracción) y la
  evalúa con schedule_evaluator (objetivo = penalización total; inf si falla).
- protocol.seed_for: semilla = f(instancia, repetición), igual para todas las
  configuraciones, para que las comparaciones sean emparejadas.

Funciona en dos disposiciones:
- Repositorio: este archivo está en experimentos/ y el código en src/ y metaheuristicas/.
- Zip de entrega: todos los .py en la misma carpeta e instances/ al lado.
"""

import importlib
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE / "runner.py").is_file():  # zip de entrega (todo plano)
    ROOT = HERE
    OUT_DIR = HERE
else:  # repositorio
    ROOT = HERE.parent
    OUT_DIR = HERE
    sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
INSTANCES_DIR = ROOT / "instances"

import protocol  # noqa: E402
from runner import git_commit, run_one  # noqa: E402

ALL_INSTANCES = list(protocol.INSTANCES)
DEADLINE = protocol.DEADLINE  # 120 s por ejecución

# Ruta de la clase en el repositorio y, como alternativa, en el zip de entrega.
CLASSES = {
    "milp": ("milp.MILP",),
    "vns_tabu": ("metaheuristicas.vns_tabu.metaheuristic.Metaheuristic",
                 "metaheuristic.Metaheuristic"),
    "metaheuristic": ("metaheuristicas.local_search.metaheuristic.Metaheuristic",
                      "metaheuristic_local_search.Metaheuristic"),
    "random_search": ("metaheuristicas.baselines_rs_ga.metaheuristic_bl_rs.Metaheuristic",
                      "metaheuristic_bl_rs.Metaheuristic"),
    "genetic": ("metaheuristicas.baselines_rs_ga.metaheuristic_bl_ga.Metaheuristic",
                "metaheuristic_bl_ga.Metaheuristic"),
}


def resolve_class(method):
    """Devuelve la primera ruta 'modulo.Clase' importable para el método."""
    errors = []
    for path in CLASSES[method]:
        module, name = path.rsplit(".", 1)
        try:
            getattr(importlib.import_module(module), name)
            return path
        except (ImportError, AttributeError) as exc:
            errors.append(f"{path}: {exc}")
    raise ImportError(f"No se encuentra la clase de {method!r}: " + "; ".join(errors))


def instance_name(text):
    """'1', '01' o '01.json' -> '01.json'."""
    text = text.strip()
    if text.endswith(".json"):
        return text
    return f"{int(text):02d}.json"


def build_runs(method, configs, instances, repetitions, deadline):
    """Matriz instancia -> repetición -> configuración (misma semilla por bloque)."""
    clase = resolve_class(method)
    runs = []
    for instance in instances:
        for rep in range(repetitions):
            for config, params in configs.items():
                runs.append({
                    "run_id": f"{method}|{config}|{instance}|{rep}",
                    "method": method, "config": config, "params": params,
                    "clase": clase, "instance": instance, "repetition": rep,
                    "seed": protocol.seed_for(instance, rep), "deadline": deadline,
                    "path": str(INSTANCES_DIR / instance),
                })
    return runs


def load_results(path):
    path = Path(path)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def execute(runs, out_path):
    """Ejecuta las pruebas pendientes y añade cada resultado al JSONL (reanudable)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = {record["run_id"] for record in load_results(out_path)}
    missing = sorted({r["instance"] for r in runs if not Path(r["path"]).is_file()})
    if missing:
        raise SystemExit(f"Faltan instancias en {INSTANCES_DIR}: {', '.join(missing)}")
    pending = [run for run in runs if run["run_id"] not in done]
    commit = git_commit()
    print(f"{len(pending)} ejecuciones pendientes ({len(runs) - len(pending)} ya guardadas) "
          f"-> {out_path}", flush=True)
    for index, run in enumerate(pending, 1):
        record = run_one(run, commit)
        with out_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"[{index}/{len(pending)}] {record['run_id']} -> {record['status']} "
              f"obj={record['objective']} t={record['elapsed']}s", flush=True)


# ----------------------------------------------------------------------
# Análisis
# ----------------------------------------------------------------------
def _objective(record):
    """Objetivo de una ejecución; inf si no es OK (regla del enunciado)."""
    if record.get("status") != "OK" or record.get("objective") is None:
        return math.inf
    return float(record["objective"])


def _fmt(value):
    return "inf" if value == math.inf else f"{value:.1f}"


def group(records, methods=None):
    """{etiqueta: {instancia: [(objetivo, tiempo, repetición), ...]}}."""
    data = defaultdict(lambda: defaultdict(list))
    for record in records:
        if methods and record["method"] not in methods:
            continue
        label = f"{record['method']}:{record['config']}"
        data[label][record["instance"]].append(
            (_objective(record), float(record["elapsed"]), record["repetition"])
        )
    return data


def summary_table(data):
    """Media, desviación, mejor valor, tiempo medio y nº de fallos por configuración e instancia."""
    instances = sorted({i for per in data.values() for i in per})
    print("\nResumen por configuración e instancia (objetivo: menor es mejor; inf = fallo)")
    print(f"{'configuración':32} {'inst':8} {'n':>3} {'media':>8} {'desv':>7} "
          f"{'mejor':>7} {'t medio':>8} {'fallos':>6}")
    for label in sorted(data):
        for instance in instances:
            runs = data[label].get(instance, [])
            if not runs:
                continue
            values = [v for v, _, _ in runs]
            finite = [v for v in values if v != math.inf]
            mean = statistics.fmean(values) if len(finite) == len(values) else math.inf
            sd = statistics.stdev(finite) if len(finite) > 1 and mean != math.inf else 0.0
            best = min(values)
            time_mean = statistics.fmean(t for _, t, _ in runs)
            print(f"{label:32} {instance:8} {len(runs):>3} {_fmt(mean):>8} {sd:>7.1f} "
                  f"{_fmt(best):>7} {time_mean:>8.1f} {len(values) - len(finite):>6}")


def average_ranks(data):
    """Rango medio por instancia (Derrac et al., 2011): media del objetivo y, si empata, tiempo."""
    labels = sorted(data)
    # Solo instancias en las que se han ejecutado todas las configuraciones.
    instances = sorted(set.intersection(*(set(data[label]) for label in labels)))
    ranks = defaultdict(list)
    for instance in instances:
        keys = {}
        for label in labels:
            runs = data[label][instance]
            values = [v for v, _, _ in runs]
            mean = math.inf if math.inf in values else statistics.fmean(values)
            keys[label] = (mean, statistics.fmean(t for _, t, _ in runs))
        ordered = sorted(labels, key=lambda l: keys[l])
        position = 0
        while position < len(ordered):  # empates exactos: rango medio
            end = position
            while end + 1 < len(ordered) and keys[ordered[end + 1]] == keys[ordered[position]]:
                end += 1
            for label in ordered[position:end + 1]:
                ranks[label].append((position + end) / 2 + 1)
            position = end + 1
    result = {label: statistics.fmean(r) for label, r in ranks.items() if r}
    print(f"\nRango medio sobre {len(instances)} instancias (1 = mejor):")
    for label, rank in sorted(result.items(), key=lambda item: item[1]):
        print(f"  {rank:5.2f}  {label}")
    return result, instances


def _blocks(data, labels, instances, per_run):
    """Matriz bloques x configuraciones. per_run=True: un bloque por (instancia, repetición)."""
    rows = []
    for instance in instances:
        if per_run:
            reps = set.intersection(*({r for _, _, r in data[l][instance]} for l in labels))
            for rep in sorted(reps):
                row = []
                for label in labels:
                    value = next(v for v, _, r in data[label][instance] if r == rep)
                    row.append(value)
                rows.append(row)
        else:
            row = []
            for label in labels:
                values = [v for v, _, _ in data[label][instance]]
                row.append(math.inf if math.inf in values else statistics.fmean(values))
            rows.append(row)
    return rows


def significance(data, instances, per_run, alpha=0.05):
    """Friedman entre todas las configuraciones y Wilcoxon (Holm) de la mejor contra cada otra.

    Los fallos (inf) se sustituyen por un valor mayor que cualquier otro observado:
    las dos pruebas son de rangos, así que solo importa que queden los últimos.
    """
    try:
        from scipy import stats
    except ImportError:
        print("\n(scipy no está instalado: se omiten las pruebas de significancia)")
        return
    labels = sorted(data)
    if len(labels) < 2:
        return
    rows = _blocks(data, labels, instances, per_run)
    finite = [v for row in rows for v in row if v != math.inf]
    worst = (max(finite) if finite else 0) + 1
    rows = [[worst if v == math.inf else v for v in row] for row in rows]
    columns = list(zip(*rows))
    unit = "(instancia, repetición)" if per_run else "instancia (media de repeticiones)"
    print(f"\nPruebas no paramétricas emparejadas; bloque = {unit}; n = {len(rows)}; alfa = {alpha}")

    if len(labels) >= 3 and len(rows) >= 2:
        statistic, p_value = stats.friedmanchisquare(*columns)
        verdict = "hay diferencias" if p_value < alpha else "no se detectan diferencias"
        print(f"  Friedman: chi2 = {statistic:.3f}, p = {p_value:.4g} -> {verdict}")

    mean_rank = {l: statistics.fmean(stats.rankdata(row)[i] for row in rows)
                 for i, l in enumerate(labels)}
    best = min(labels, key=mean_rank.get)
    tests = []
    for label in labels:
        if label == best:
            continue
        a = columns[labels.index(best)]
        b = columns[labels.index(label)]
        if all(x == y for x, y in zip(a, b)):
            tests.append((label, 1.0))
            continue
        try:
            tests.append((label, stats.wilcoxon(a, b).pvalue))
        except ValueError:
            tests.append((label, 1.0))
    # Corrección de Holm para comparaciones múltiples contra la mejor.
    tests.sort(key=lambda item: item[1])
    m, running = len(tests), 0.0
    print(f"  Wilcoxon de {best} contra cada configuración (p ajustado por Holm):")
    for position, (label, p_value) in enumerate(tests):
        running = max(running, min(1.0, (m - position) * p_value))
        mark = "significativo" if running < alpha else "no significativo"
        print(f"    vs {label:32} p_holm = {running:.4g}  {mark}")


def analyze(records, methods=None, per_run=True):
    data = group(records, methods)
    if not data:
        print("No hay resultados que analizar.")
        return
    summary_table(data)
    _, instances = average_ranks(data)
    significance(data, instances, per_run)
