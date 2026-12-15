"""Ejecución en directo para la defensa: MILP con el log de OR-Tools o VNS-Tabu.

No modifica el código entregado. Para ver el log del solver, activa la salida de
OR-Tools (EnableOutput) sobre el solver que crea milp.py y después ejecuta el
modelo tal cual. Al terminar puntúa el horario con el evaluador común.

Uso, desde la raíz del repositorio:
    python docs/defensa/ejecutar_con_log.py -i instances/03.json -d 30
    python docs/defensa/ejecutar_con_log.py -i instances/06.json -d 120 --solver SCIP
    python docs/defensa/ejecutar_con_log.py -i instances/06.json -d 30 --vns --seed 2026
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from ortools.linear_solver import pywraplp  # noqa: E402
from schedule_evaluator import evaluate_schedule  # noqa: E402

NOMBRES = {
    pywraplp.Solver.OPTIMAL: "OPTIMAL (óptimo demostrado)",
    pywraplp.Solver.FEASIBLE: "FEASIBLE (solución sin demostrar optimalidad)",
    pywraplp.Solver.INFEASIBLE: "INFEASIBLE",
    pywraplp.Solver.NOT_SOLVED: "NOT_SOLVED",
}


def activar_log_ortools():
    """Hace que cada solver creado por milp.py escriba su log en la consola."""
    original = pywraplp.Solver.CreateSolver

    def con_log(nombre):
        solver = original(nombre)
        if solver is not None:
            solver.EnableOutput()
        return solver

    pywraplp.Solver.CreateSolver = staticmethod(con_log)


def informe(schedule, instancia, segundos):
    if not schedule:
        print("\nSin horario: no se encontró solución dentro del plazo.")
        return
    ev = evaluate_schedule(schedule, instancia)
    print(f"\nFactible: {ev.feasible}   Penalización (evaluador): {ev.total_penalty:g}   "
          f"Tiempo total: {segundos:.1f} s")
    for nombre, valor in ev.penalties.items():
        print(f"  {nombre:<20} {valor}")
    for v in ev.violations[:5]:
        print("  violación:", v)


def main():
    # Salida en UTF-8 y línea a línea, para que no se mezcle con el log del solver.
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-i", "--instance", required=True, help="ruta del JSON de la instancia")
    p.add_argument("-d", "--deadline", type=float, default=120, help="segundos (por defecto 120)")
    p.add_argument("--solver", default="CBC", help="CBC (por defecto), SCIP o Highs")
    p.add_argument("--vns", action="store_true", help="ejecuta VNS-Tabu en lugar del MILP")
    p.add_argument("--seed", type=int, default=2026, help="semilla de VNS-Tabu")
    a = p.parse_args()

    with open(a.instance, encoding="utf-8") as f:
        instancia = json.load(f)

    inicio = time.monotonic()
    if a.vns:
        from metaheuristicas.vns_tabu.metaheuristic import Metaheuristic
        metodo = Metaheuristic(a.deadline, a.instance, seed=a.seed)
        print(f"VNS-Tabu · {a.instance} · {a.deadline:g} s · semilla {a.seed}")
        metodo.run()
        print("Motivo de parada:", getattr(metodo, "termination_reason", "?"))
    else:
        activar_log_ortools()
        from milp import MILP
        metodo = MILP(a.deadline, a.instance, solver_type=a.solver)
        print(f"MILP · {a.solver} · {a.instance} · {a.deadline:g} s  (debajo, el log de OR-Tools)\n")
        metodo.run()
        estado = getattr(metodo, "solver_status", None)
        print("\nEstado del solver:", NOMBRES.get(estado, estado))
        print("Límite que recibió el solver (s):", getattr(metodo, "solver_limit_seconds", None))
        fases = getattr(metodo, "phase_seconds", {}) or {}
        print("Tiempos por fase (s):", {k: round(v, 2) for k, v in fases.items() if v is not None})
    informe(metodo.get_best_solution(), instancia, time.monotonic() - inicio)


if __name__ == "__main__":
    main()
