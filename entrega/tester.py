"""Tester de la entrega, basado en la plantilla tester.py del enunciado.

Ejecuta Metaheuristic (o MILP con --milp) igual que en el torneo: se construye el
objeto con (deadline, instancia), se llama a run() con func_timeout y se lee
get_best_solution(). Después comprueba el formato del torneo y, si
schedule_evaluator.py está disponible, la factibilidad y la penalización.

Uso (dentro del zip de entrega, o desde entrega/ en el repositorio):
    python tester.py -d 120 -i instances/01.json
    python tester.py -d 120 -i instances/01.json --milp
"""

import sys
import time
from pathlib import Path

import click  # Requiere pip install click

try:
    from func_timeout import FunctionTimedOut, func_timeout  # Requiere pip install func_timeout
except ImportError:  # Alternativa equivalente si func_timeout no está instalado
    import threading

    class FunctionTimedOut(Exception):
        pass

    def func_timeout(timeout, function):
        worker = threading.Thread(target=function, daemon=True)
        worker.start()
        worker.join(timeout)
        if worker.is_alive():
            raise FunctionTimedOut()

HERE = Path(__file__).resolve().parent
if not (HERE / "milp.py").is_file():  # repositorio: el código está fuera de entrega/
    ROOT = HERE.parent
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "metaheuristicas" / "vns_tabu")]


@click.command()
@click.option("-d", "--deadline", type=int, default=180, help="Execution deadline")
@click.option("-i", "--instance", type=click.Path(exists=True), required=True,
              help="Path to the problem instance to be solved")
@click.option("--milp", "use_milp", is_flag=True, help="Ejecuta milp.MILP en vez de Metaheuristic")
def run_metaheuristic(deadline, instance, use_milp):
    if use_milp:
        from milp import MILP as Method
    else:
        from metaheuristic import Metaheuristic as Method

    met = Method(deadline, instance)
    try:
        t1 = time.time()
        func_timeout(deadline, met.run)
        total_time = time.time() - t1
    except FunctionTimedOut:
        total_time = deadline
    solution = met.get_best_solution()

    print(f"Método:       {Method.__module__}.{Method.__name__}")
    print(f"Instancia:    {instance}")
    print(f"Tiempo:       {total_time:.2f} s de {deadline} s")
    if not solution:
        print("Resultado:    SIN SOLUCIÓN (cuenta como inf)")
        return

    import json
    with open(instance, encoding="utf-8") as handle:
        data = json.load(handle)
    shift_ids = {shift["shift_id"] for shift in data["shifts"]} | {"OFF"}
    format_ok = (
        isinstance(solution, list) and len(solution) == len(data["nurses"])
        and all(isinstance(row, list) and len(row) == data["number_of_days"] for row in solution)
        and all(isinstance(cell, str) and cell in shift_ids for row in solution for cell in row)
    )
    print(f"Formato:      {'OK (lista de listas de cadenas, OFF = libre)' if format_ok else 'INCORRECTO'}")

    try:
        from schedule_evaluator import evaluate_schedule
    except ImportError:
        print("(schedule_evaluator.py no está: no se calcula la penalización)")
        return
    evaluation = evaluate_schedule(solution, data)
    print(f"Factible:     {evaluation.feasible}")
    if evaluation.feasible:
        print(f"Penalización: {evaluation.total_penalty}")
        print(f"Desglose:     {dict(evaluation.penalties)}")
    else:
        print(f"Violaciones:  {evaluation.violations[:5]}")


if __name__ == "__main__":
    run_metaheuristic()
