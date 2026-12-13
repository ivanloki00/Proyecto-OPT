"""
PROTOCOLO EXPERIMENTAL (tarea #21)

Reglas fijadas ANTES de ejecutar el benchmark:
- Presupuesto: 120 s por ejecucion y metodo (lectura + inicializacion + busqueda
  + extraccion de la solucion). Se mide de extremo a extremo.
- Ejecucion secuencial, un solo hilo y sin otros procesos pesados en la maquina,
  para que los tiempos sean comparables.
- Metrica principal: total_penalty de schedule_evaluator.evaluate_schedule
  (menor es mejor). Desempate: tiempo de ejecucion.
- Infactible, sin solucion, error o timeout => objetivo = inf.
- Las ejecuciones fallidas se guardan SIEMPRE; no se eliminan ni se repiten.
- Semilla = f(instancia, repeticion), identica para todos los metodos y
  configuraciones (comparacion emparejada).
- Los parámetros seleccionados mediante el análisis de sensibilidad:
    2 instancias, 3 semillas, 3 configuraciones por algoritmo y 120 s.
    Se selecciona la configuración con menor penalización media. 
"""
import math
from itertools import product

# ---------- Parametros globales ----------
DEADLINE = 120                      # segundos por ejecucion
INSTANCES = [f"{i:02d}.json" for i in range(1, 8)]
BASE_SEED = 2026                    # semilla base del experimento

# ---------- Metodos y configuraciones ----------
# "clase": modulo.Clase a importar. "enabled": False si aun no esta disponible.
# "kwargs": argumentos opcionales del constructor (ademas de deadline y ruta).
METHODS = {
    "milp": {
        "clase": "milp.MILP",
        "stochastic": False,
        "repetitions": 3,
        "enabled": True,
        "configs": {
            "scip": {"solver_type": "SCIP"},
            "cbc": {"solver_type": "CBC"},
            "highs": {"solver_type": "Highs"},
        },
    },
    "metaheuristic": {
    "clase": "metaheuristicas.local_search.metaheuristic.Metaheuristic",
    "stochastic": True,
    "repetitions": 10,
    "enabled": True,
    "configs": {
        "default": {"swap_probability": 0.50}
        },
    },
    "vns_tabu": {
    "clase": "metaheuristicas.vns_tabu.metaheuristic.Metaheuristic",
    "stochastic": True,
    "repetitions": 10,
    "enabled": True,
    "configs": {
        "default": {"cand_size": 200}
        },
    },
    "random_search": {
        "clase": "metaheuristicas.baselines_rs_ga.metaheuristic_bl_rs.Metaheuristic",
        "stochastic": True,
        "repetitions": 10,
        "enabled": True,
        "configs": {"default": {}},
    },
    "genetic": {
        "clase": "metaheuristicas.baselines_rs_ga.metaheuristic_bl_ga.Metaheuristic",
        "stochastic": True,
        "repetitions": 10,
        "enabled": True,
        "configs": {"default": {}},
    },
}

# ---------- Estados de una ejecucion y su tratamiento ----------
# Todos los estados distintos de OK puntuan objetivo = inf.
ESTADOS = {
    "OK": "solucion factible devuelta dentro del tiempo",
    "INFEASIBLE": "devuelve solucion que incumple restricciones duras",
    "NO_SOLUTION": "get_best_solution() vacio o None",
    "TIMEOUT": "supera 120 s (tiempo registrado = DEADLINE)",
    "ERROR": "excepcion (se guarda el mensaje en 'error')",
}

# ---------- Formato de salida: una linea JSON por ejecucion ----------
CAMPOS_RESULTADO = [
    "run_id",        # "metodo|config|instancia|rep" (clave unica, permite reanudar)
    "method", "config", "params",   # params = kwargs del constructor
    "instance", "repetition", "seed",
    "status",        # uno de ESTADOS
    "feasible",      # bool
    "objective",     # total_penalty o null si inf (JSON no admite inf)
    "penalties",     # dict con las 9 componentes (null si no hay solucion)
    "elapsed",       # segundos de pared
    "deadline",      # presupuesto aplicado
    "error",         # texto o null
    "timestamp",     # ISO 8601
    "commit",        # version del codigo (git rev-parse HEAD)
]


def seed_for(instance, rep):
    """Semilla determinista: depende solo de instancia y repeticion."""
    return BASE_SEED + 1000 * INSTANCES.index(instance) + rep


def metric_key(objective, elapsed):
    """Clave de ordenacion: objetivo y, en empate, tiempo. None => inf."""
    return (math.inf if objective is None else objective, elapsed)


def build_matrix(pilot=False):
    """
    Devuelve la lista de ejecuciones. Orden: instancia -> repeticion -> metodo
    -> configuracion, para que si se corta a mitad los resultados parciales
    sigan equilibrados entre metodos.
    pilot=True: piloto reducido para #23 (instancias 01 y 06, 1 rep, 20 s).
    """
    instances = ["01.json", "06.json"] if pilot else INSTANCES
    deadline = 20 if pilot else DEADLINE
    max_reps = max(m["repetitions"] for m in METHODS.values())
    runs = []
    for inst, rep in product(instances, range(max_reps)):
        for name, m in METHODS.items():
            if not m["enabled"]:
                continue
            reps = 1 if pilot else m["repetitions"]
            if rep >= reps:
                continue
            for cfg_name, kwargs in m["configs"].items():
                runs.append({
                    "run_id": f"{name}|{cfg_name}|{inst}|{rep}",
                    "method": name, "config": cfg_name, "params": kwargs,
                    "clase": m["clase"], "instance": inst, "repetition": rep,
                    "seed": seed_for(inst, rep), "deadline": deadline,
                })
    return runs


if __name__ == "__main__":
    for pilot in (False, True):
        runs = build_matrix(pilot)
        horas = sum(r["deadline"] for r in runs) / 3600
        print(f"{'PILOTO' if pilot else 'COMPLETA'}: {len(runs)} ejecuciones, "
              f"coste maximo {horas:.1f} h")
    ids = [r["run_id"] for r in build_matrix()]
    assert len(ids) == len(set(ids)), "run_id duplicado"