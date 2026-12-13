"""Experimentos de configuración del modelo MILP (selección de solver).

El modelo es el mismo en todas las configuraciones; lo que se elige es el solver
gratuito de OR-Tools que lo resuelve mejor en 120 s: SCIP, CBC o HiGHS.

Reglas del enunciado que se cumplen:
- 120 s por ejecución con lectura, construcción, resolución y extracción incluidas
  (runner.run_one corta la ejecución al límite; si no devuelve nada a tiempo, TIMEOUT).
- Métrica: objetivo de la mejor solución (evaluador independiente); desempate por
  tiempo; infactible, sin solución o fuera de tiempo = inf.
- Un solo hilo (MILP fija SetNumThreads(1)) y ejecuciones secuenciales.
- Varias repeticiones por configuración: el solver es determinista, pero el tiempo
  (y con él lo que se alcanza a resolver antes del límite) varía entre ejecuciones.

Etapas (--stage):
  size     Tamaño del modelo por instancia (variables binarias, totales y restricciones).
  solvers  Ejecuta SCIP, CBC y HiGHS en las instancias y analiza los resultados.
  analyze  Solo analiza un archivo de resultados ya existente (--results).

Ejemplos (desde la raíz del repositorio):
  python experimentos/experiments_milp.py --stage size
  python experimentos/experiments_milp.py --stage solvers
  python experimentos/experiments_milp.py --stage analyze --results experimentos/resultados_benchmark.jsonl
  python experimentos/experiments_milp.py --stage solvers --quick   # prueba de humo
"""

import argparse
import time

import experiments_common as common

SOLVER_CONFIGS = {
    "scip": {"solver_type": "SCIP"},
    "cbc": {"solver_type": "CBC"},
    "highs": {"solver_type": "Highs"},
}
REPETITIONS = 3


def model_size(instances):
    """Construye el modelo (sin resolverlo) y cuenta variables y restricciones."""
    from milp import MILP

    print(f"{'instancia':10} {'enfermeras':>10} {'días':>5} {'turnos':>6} "
          f"{'x binarias':>10} {'variables':>10} {'restricciones':>13} {'t constr. (s)':>13}")
    for instance in instances:
        path = str(common.INSTANCES_DIR / instance)
        model = MILP(common.DEADLINE, path)
        started = time.monotonic()
        model.read_problem_instance(path)
        solver = model._build_model(started + 600)
        elapsed = time.monotonic() - started
        print(f"{instance:10} {len(model.nurses):>10} {model.number_of_days:>5} "
              f"{len(model.shifts):>6} {len(model.variables):>10} {solver.NumVariables():>10} "
              f"{solver.NumConstraints():>13} {elapsed:>13.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--stage", choices=("size", "solvers", "analyze"), required=True)
    parser.add_argument("--instances", help="lista separada por comas, p. ej. 01,06")
    parser.add_argument("--reps", type=int, default=REPETITIONS)
    parser.add_argument("--deadline", type=float, default=common.DEADLINE)
    parser.add_argument("--solvers", help="subconjunto de scip,cbc,highs")
    parser.add_argument("--out", help="archivo JSONL de resultados")
    parser.add_argument("--results", help="archivo JSONL a analizar (stage analyze)")
    parser.add_argument("--quick", action="store_true",
                        help="prueba de humo: instancia 01, 1 repetición, 15 s")
    args = parser.parse_args()

    instances = common.ALL_INSTANCES
    if args.quick:
        instances, args.reps, args.deadline = ["01.json"], 1, min(args.deadline, 15)
    if args.instances:
        instances = [common.instance_name(i) for i in args.instances.split(",")]

    if args.stage == "size":
        model_size(instances)
        return
    if args.stage == "analyze":
        records = common.load_results(args.results or common.OUT_DIR / "resultados_solvers_milp.jsonl")
        common.analyze(records, methods={"milp"}, per_run=False)
        return

    configs = SOLVER_CONFIGS
    if args.solvers:
        configs = {k: v for k, v in configs.items() if k in args.solvers.lower().split(",")}
    runs = common.build_runs("milp", configs, instances, args.reps, args.deadline)
    out = args.out or common.OUT_DIR / (("quick_" if args.quick else "") + "resultados_solvers_milp.jsonl")
    common.execute(runs, out)
    # MILP determinista: el bloque de las pruebas es la instancia (media de repeticiones).
    common.analyze(common.load_results(out), methods={"milp"}, per_run=False)


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
