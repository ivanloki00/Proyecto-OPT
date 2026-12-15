"""Experimentos de configuración de la metaheurística entregada (VNS + búsqueda tabú).

Reglas del enunciado que se cumplen:
- 120 s por ejecución, contando lectura, preparación, inicialización y búsqueda
  (runner.run_one lanza cada ejecución en un proceso aparte y corta al límite).
- Métrica de una ejecución: objetivo de la mejor solución (penalización total del
  evaluador independiente); desempate por tiempo; infactible o sin solución = inf.
- Cada configuración se repite varias veces y se compara por la media.
- Comparación emparejada: la semilla depende solo de (instancia, repetición), así
  que la i-ésima ejecución parte de la misma solución inicial y del mismo generador
  aleatorio en todas las configuraciones.
- Resultados en JSONL, reanudables y reproducibles; el análisis usa rangos medios
  (Derrac et al., 2011), Friedman y Wilcoxon con corrección de Holm.

Etapas (--stage):
  tuning      Selección de operadores (pesos de los vecindarios) y de hiperparámetros:
              rejilla de cand_size (la del análisis de sensibilidad #26) + búsqueda
              aleatoria reproducible en el espacio de hiperparámetros.
  comparison  Configuración por defecto (la mejor del tuning) contra la búsqueda local
              y los baselines del torneo (random search y GA) en las 7 instancias.
  analyze     Solo analiza un archivo de resultados ya existente (--results).

Ejemplos (desde la raíz del repositorio):
  python experimentos/experiments_metaheuristic.py --stage tuning
  python experimentos/experiments_metaheuristic.py --stage comparison
  python experimentos/experiments_metaheuristic.py --stage analyze \
      --results experimentos/resultados_benchmark.jsonl
  # Prueba rápida (comprueba que todo funciona; no sirve para concluir nada):
  python experimentos/experiments_metaheuristic.py --stage tuning --quick
"""

import argparse
import random

import experiments_common as common

# Valores por defecto actuales de Metaheuristic (deben ser los mejores encontrados).
DEFAULTS = {
    "cand_size": 200, "ls_patience": 80, "tenure_min": 6, "tenure_max": 14,
    "shake_moves": 2, "restart_after": 40, "kick_moves": 12, "block_max": 6,
    "row_gap_max": 7, "neighborhood_weights": (0.40, 0.30, 0.15, 0.15),
}

# Selección de operadores: probabilidad de (cell, swap_day, row_swap, block_swap).
OPERATOR_CONFIGS = {
    "ops_solo_cell": {"neighborhood_weights": [1.0, 0.0, 0.0, 0.0]},
    "ops_sin_block_swap": {"neighborhood_weights": [0.45, 0.35, 0.20, 0.0]},
    "ops_sin_row_swap": {"neighborhood_weights": [0.45, 0.35, 0.0, 0.20]},
    "ops_uniforme": {"neighborhood_weights": [0.25, 0.25, 0.25, 0.25]},
}

# Rejilla de un factor (la misma que el análisis de sensibilidad del equipo).
GRID_CONFIGS = {
    "cand_100": {"cand_size": 100},
    "cand_400": {"cand_size": 400},
}

# Espacio de la búsqueda aleatoria de hiperparámetros.
SEARCH_SPACE = {
    "cand_size": [100, 200, 300, 400],
    "ls_patience": [40, 80, 160],
    "tenure": [(3, 8), (6, 14), (10, 20)],
    "shake_moves": [1, 2, 4],
    "restart_after": [20, 40, 80],
    "kick_moves": [6, 12, 24],
}

TUNING_INSTANCES = ["01.json", "06.json"]  # una pequeña y una grande, como en #26
TUNING_REPETITIONS = 3
COMPARISON_REPETITIONS = 10                # como en el torneo


def random_configs(samples, seed):
    """Muestras reproducibles del espacio de búsqueda (sin repetir la configuración por defecto)."""
    rng = random.Random(seed)
    configs, seen = {}, set()
    while len(configs) < samples:
        choice = {key: rng.choice(values) for key, values in SEARCH_SPACE.items()}
        tenure_min, tenure_max = choice.pop("tenure")
        choice.update(tenure_min=tenure_min, tenure_max=tenure_max)
        key = tuple(sorted(choice.items()))
        if key in seen or all(DEFAULTS[k] == v for k, v in choice.items()):
            continue
        seen.add(key)
        configs[f"rs_{len(configs) + 1:02d}"] = choice
    return configs


def tuning_configs(samples, seed):
    configs = {"default": {}}
    configs.update(OPERATOR_CONFIGS)
    configs.update(GRID_CONFIGS)
    configs.update(random_configs(samples, seed))
    return configs


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--stage", choices=("tuning", "comparison", "analyze"), required=True)
    parser.add_argument("--instances", help="lista separada por comas, p. ej. 01,06")
    parser.add_argument("--reps", type=int, help="repeticiones por configuración")
    parser.add_argument("--deadline", type=float, default=common.DEADLINE)
    parser.add_argument("--samples", type=int, default=6,
                        help="configuraciones de la búsqueda aleatoria (tuning)")
    parser.add_argument("--search-seed", type=int, default=2026)
    parser.add_argument("--configs", help="solo estas configuraciones (separadas por comas)")
    parser.add_argument("--out", help="archivo JSONL de resultados")
    parser.add_argument("--results", help="archivo JSONL a analizar (stage analyze)")
    parser.add_argument("--quick", action="store_true",
                        help="prueba de humo: 1 instancia, 1 repetición, 10 s, pocas configuraciones")
    args = parser.parse_args()

    if args.stage == "analyze":
        records = common.load_results(args.results or common.OUT_DIR / "resultados_tuning_vns.jsonl")
        # Bloque = instancia (media de las repeticiones): las ejecuciones de una misma instancia
        # no son independientes (sección VII del informe, fallo (vi) de la sección II).
        common.analyze(records, methods={"vns_tabu", "metaheuristic", "random_search", "genetic"},
                       per_run=False)
        return

    if args.stage == "tuning":
        configs = tuning_configs(args.samples, args.search_seed)
        instances, reps = TUNING_INSTANCES, TUNING_REPETITIONS
        default_out = "resultados_tuning_vns.jsonl"
        plan = [("vns_tabu", configs)]
    else:
        instances, reps = common.ALL_INSTANCES, COMPARISON_REPETITIONS
        default_out = "resultados_comparacion_metaheuristicas.jsonl"
        plan = [("vns_tabu", {"default": {}}), ("metaheuristic", {"default": {}}),
                ("random_search", {"default": {}}), ("genetic", {"default": {}})]

    if args.quick:
        instances, reps, args.deadline = ["01.json"], 1, min(args.deadline, 10)
        plan = [(m, dict(list(c.items())[:3])) for m, c in plan]
        default_out = "quick_" + default_out
    if args.instances:
        instances = [common.instance_name(i) for i in args.instances.split(",")]
    if args.reps:
        reps = args.reps
    if args.configs:
        wanted = set(args.configs.split(","))
        plan = [(m, {k: v for k, v in c.items() if k in wanted}) for m, c in plan]

    for method, configs in plan:
        for name, params in configs.items():
            print(f"  {method}:{name} = {params or 'valores por defecto'}")
    runs = []
    for method, configs in plan:
        runs += common.build_runs(method, configs, instances, reps, args.deadline)
    # Orden instancia -> repetición: si se corta, los parciales siguen equilibrados.
    runs.sort(key=lambda r: (r["instance"], r["repetition"]))
    out = args.out or common.OUT_DIR / default_out
    common.execute(runs, out)
    common.analyze(common.load_results(out), methods={m for m, _ in plan}, per_run=False)


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
