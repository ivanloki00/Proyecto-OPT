"""Curvas de convergencia (mejor penalización frente al tiempo) para la figura del informe.

Ejecuta cada método en un hilo con el mismo plazo y las mismas semillas que las
repeticiones 0-4 del benchmark, y cada 0,5 s lee get_best_solution() y la evalúa con
schedule_evaluator. Solo es instrumentación para la figura: no forma parte de los
métodos entregados ni del benchmark.

    python docs/informe/latex/convergence.py            # ~1 h (5 repeticiones)
Salida: docs/informe/latex/data/convergence.json
"""

import importlib
import json
import random
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

import protocol  # noqa: E402
from schedule_evaluator import evaluate_schedule  # noqa: E402

METHODS = {
    "VNS-Tabu": "metaheuristicas.vns_tabu.metaheuristic.Metaheuristic",
    "Local search": "metaheuristicas.local_search.metaheuristic.Metaheuristic",
    "Genetic (baseline)": "metaheuristicas.baselines_rs_ga.metaheuristic_bl_ga.Metaheuristic",
}
INSTANCES = ["01.json", "06.json"]
DEADLINE = 120
STEP = 0.5
OUT = HERE / "data" / "convergence.json"


REPETITIONS = 5


def trace(class_path, instance, repetition=0):
    module, name = class_path.rsplit(".", 1)
    cls = getattr(importlib.import_module(module), name)
    seed = protocol.seed_for(instance, repetition)
    random.seed(seed)
    path = str(ROOT / "instances" / instance)
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    method = cls(DEADLINE, path, seed=seed)
    worker = threading.Thread(target=method.run, daemon=True)
    started = time.monotonic()
    worker.start()
    points, last = [], None
    while True:
        elapsed = time.monotonic() - started
        solution = method.get_best_solution()
        if solution:
            evaluation = evaluate_schedule(solution, data)
            cost = evaluation.total_penalty if evaluation.feasible else None
            if cost is not None and cost != last:
                points.append([round(elapsed, 2), cost])
                last = cost
        if not worker.is_alive() or elapsed >= DEADLINE:
            break
        time.sleep(STEP)
    worker.join(5)
    if last is not None:
        points.append([round(min(time.monotonic() - started, DEADLINE), 2), last])
    return {"seed": seed, "points": points}


def main():
    OUT.parent.mkdir(exist_ok=True)
    results = json.loads(OUT.read_text(encoding="utf-8")) if OUT.is_file() else {}
    # Claves antiguas "metodo|instancia" = repetición 0.
    for key in [k for k in results if k.count("|") == 1]:
        results[f"{key}|0"] = results.pop(key)
    for repetition in range(REPETITIONS):
        for instance in INSTANCES:
            for label, class_path in METHODS.items():
                key = f"{label}|{instance}|{repetition}"
                if key in results:
                    continue
                results[key] = trace(class_path, instance, repetition)
                print(key, results[key]["points"][-1] if results[key]["points"] else None, flush=True)
                OUT.write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
