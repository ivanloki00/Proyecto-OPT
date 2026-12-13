"""Auditoría del objetivo MILP y medición individual de las siete instancias.

Desde la raíz del repositorio, con OR-Tools y SCIP instalados:
    python -B docs/historico/issues_camilo/tarea15_objetivo.py --test
    python -B docs/historico/issues_camilo/tarea15_objetivo.py --output docs/historico/issues_camilo/resultados-tarea15.jsonl

El MILP mide las fases desde la entrada a run(). Cada auditoría usa además
un proceso independiente con un límite de 120 s como respaldo. Ese límite
externo incluye el arranque de Python y la comprobación posterior. Las siete
ejecuciones son secuenciales y usan un hilo de SCIP cada una.
Si run() supera el plazo, el resultado es TIMEOUT incluso con incumbente.
Se conserva el estado de SCIP como diagnóstico.
"""

import argparse
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

import ortools
from ortools.linear_solver import pywraplp

from milp import MAX_RUN_SECONDS, MILP
from schedule_evaluator import OFF, evaluate_schedule
from test_schedule_evaluator import make_instance


STATUS_NAMES = {
    getattr(pywraplp.Solver, name): name
    for name in ("OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNBOUNDED", "ABNORMAL", "MODEL_INVALID", "NOT_SOLVED")
}


class AuditedMILP(MILP):
    """Lee las nueve contribuciones mientras los objetos del solver son válidos."""

    def _extract_solution(self):
        self.components = {
            "demand": sum(v.solution_value() for v in self.demand_deviations.values()),
            "assignments": sum(v.solution_value() for v in self.assignment_under.values())
            + sum(v.solution_value() for v in self.assignment_over.values()),
        }
        for family, terms in self.streak_terms.items():
            self.components[family] = sum(v.solution_value() * weight for v, weight in terms)
        for families in (self.weekend_terms, self.preference_terms):
            for family, terms in families.items():
                self.components[family] = sum(term.solution_value() for term in terms)
        return super()._extract_solution()


def equal(left, right):
    return isclose(left, right, rel_tol=0, abs_tol=1e-5)


def audit(model, path):
    deadline = min(model.time_deadline, MAX_RUN_SECONDS)
    result = {
        "instance": path.name,
        "instance_sha256": sha256(path.read_bytes()).hexdigest(),
        "deadline_seconds": deadline,
        "solver_status": None,
        "objective": None,
        "feasible": None,
    }
    try:
        model.run()
    except Exception as exc:
        result.update(outcome="ERROR", detail=f"{type(exc).__name__}: {exc}")
    result.update(
        solver_status=STATUS_NAMES.get(model.solver_status, model.solver_status),
        phase_seconds=model.phase_seconds,
    )
    if model.phase_seconds["total"] > deadline:
        result.update(
            outcome="TIMEOUT", timeout_source="run",
            detail="run() superó el plazo. Se descarta cualquier solución tardía.",
        )
        return result
    if result.get("outcome") == "ERROR":
        return result
    if model.deadline_reached:
        result.update(outcome="NO_INCUMBENT", detail="Se agotó el presupuesto disponible para devolver un horario")
        return result
    schedule = model.get_best_solution()
    if not schedule:
        result.update(
            outcome="NO_INCUMBENT",
            detail="El solver terminó sin un horario utilizable. Consultar solver_status.",
        )
        return result

    evaluation = evaluate_schedule(schedule, model.instance)
    penalties = evaluation.penalties
    components = model.components
    differences = sorted(
        key for key in components.keys() | penalties.keys()
        if key not in components or key not in penalties or not equal(components[key], penalties[key])
    )
    matches = (
        evaluation.feasible and not differences
        and equal(model.objective_value, sum(components.values()))
        and equal(model.objective_value, evaluation.total_penalty)
    )
    result.update(
        outcome="VERIFIED" if matches else "MISMATCH",
        objective=model.objective_value,
        feasible=evaluation.feasible,
        evaluator_total=evaluation.total_penalty if evaluation.feasible else None,
        milp_components=components,
        evaluator_components=penalties,
        differing_components=differences,
        violations=evaluation.violations,
        schedule=schedule,
    )
    return result


def run_instances(output):
    executable = [sys.executable, "-B", str(Path(__file__).resolve())]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with output.open("x", encoding="utf-8") as report:
        header = {
            "git_head": revision,
            "milp_sha256": sha256((ROOT / "src" / "milp.py").read_bytes()).hexdigest(),
            "evaluator_sha256": sha256((ROOT / "src" / "schedule_evaluator.py").read_bytes()).hexdigest(),
            "runner_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "ortools": ortools.__version__,
            "solver": pywraplp.Solver.CreateSolver("SCIP").SolverVersion(),
            "threads": 1,
            "total_limit_seconds": MAX_RUN_SECONDS,
        }
        print(json.dumps(header), file=report, flush=True)
        for instance in sorted((ROOT / "instances").glob("*.json")):
            print(f"Resolviendo {instance.name}", flush=True)
            started = time.monotonic()
            try:
                process = subprocess.run(
                    [*executable, "--worker", str(instance)],
                    timeout=MAX_RUN_SECONDS, capture_output=True, encoding="utf-8",
                    check=True,
                )
                result = json.loads(process.stdout)
            except subprocess.TimeoutExpired:
                result = {
                    "instance": instance.name, "outcome": "TIMEOUT", "timeout_source": "process",
                    "detail": "Proceso interrumpido al agotar el límite externo",
                }
            except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
                result = {
                    "instance": instance.name, "outcome": "ERROR",
                    "detail": exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) else str(exc),
                }
            result["process_seconds"] = time.monotonic() - started
            print(json.dumps(result, ensure_ascii=False, allow_nan=False), file=report, flush=True)
            print(
                f"{instance.name} {result['outcome']} "
                f"{result.get('solver_status')} objetivo={result.get('objective')}",
                flush=True,
            )


class FixedMILP(AuditedMILP):
    def _create_decision_variables(self, solver):
        super()._create_decision_variables(solver)
        for (nurse, day, shift), variable in self.variables.items():
            assigned = int(self.fixed[nurse][day] == shift)
            variable.SetBounds(assigned, assigned)


class ObjectiveTests(unittest.TestCase):
    def test_all_nine_components_are_positive_and_match(self):
        instance = make_instance()
        primary, backup = instance["nurses"]
        instance["number_of_days"] = 14
        instance["nurses"].append({**backup, "nurse_id": 2})
        for shift in instance["shifts"]:
            shift["demand"] = [1] * 14
        for nurse in instance["nurses"]:
            nurse.update(max_assignments=14, max_consecutive_days=14, max_consecutive_free_days=14)
        primary.update(
            max_assignments=6,
            min_consecutive_days=2, max_consecutive_days=3,
            min_consecutive_free_days=2, max_consecutive_free_days=3,
            unwanted_patterns=["E-E"], days_off_requests=[0, 6],
            shift_off_requests=[{"day": 13, "shift_type": "L"}, {"day": 12, "shift_type": "L"}],
        )
        row = ["E", OFF, "E", "E", "E", "E", *([OFF] * 6), "E", "L"]
        # Trabaja 7 días en rachas 1, 4, 2, y libra en rachas 1 y 6.
        # Sábados y domingos son (E, OFF) y (E, L). Hay tres ventanas E-E.
        expected = dict(
            demand=7, assignments=1, working_streaks=2, free_streaks=4,
            complete_weekends=1, same_shift_weekends=1, unwanted_patterns=3,
            days_off=1, shift_off=1,
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "manual.json"
            path.write_text(json.dumps(instance), encoding="utf-8")
            model = FixedMILP(10, path)
            model.fixed = [row, ["E"] * 14, ["L"] * 14]
            result = audit(model, path)
        self.assertEqual(result["outcome"], "VERIFIED", result)
        self.assertEqual(result["milp_components"], expected)
        self.assertEqual(result["evaluator_components"], expected)
        self.assertEqual(result["objective"], 21)

    def test_solver_budget_includes_reading_and_construction(self):
        model = MILP(200, "unused.json")
        solver = Mock()
        solver.Solve.return_value = pywraplp.Solver.NOT_SOLVED
        with patch.object(model, "read_problem_instance"), patch.object(model, "_build_model", return_value=solver), patch(
            "milp.time.monotonic", side_effect=[0, 2, 5, 5, 5, 20, 20]
        ):
            model.run()
        solver.SetTimeLimit.assert_called_once_with(114000)
        self.assertEqual(model.phase_seconds, dict(read=2, build=3, solve=15, extract=None, total=20))
        self.assertEqual(model.get_best_solution(), [])

    def test_reading_can_exhaust_the_budget_and_clears_previous_solution(self):
        model = MILP(1, "unused.json")
        model.best_solution = [["E"]]
        model.objective_value = 17
        with patch.object(model, "read_problem_instance"), patch.object(model, "_build_model") as build, patch(
            "milp.time.monotonic", side_effect=[0, 2, 2]
        ):
            model.run()
        build.assert_not_called()
        self.assertTrue(model.deadline_reached)
        self.assertIsNone(model.objective_value)
        self.assertEqual(model.get_best_solution(), [])

    def test_late_feasible_incumbent_is_reported_as_timeout(self):
        solver = Mock()
        solver.Solve.return_value = pywraplp.Solver.FEASIBLE
        solver.Objective.return_value.Value.return_value = 4
        with TemporaryDirectory() as directory:
            path = Path(directory) / "late.json"
            path.write_text("{}", encoding="utf-8")
            model = MILP(120, path)
            with (
                patch.object(model, "read_problem_instance"),
                patch.object(model, "_build_model", return_value=solver),
                patch.object(model, "_extract_solution", return_value=[["E"]]) as extract,
                patch("milp.time.monotonic", side_effect=[0, 1, 2, 2, 2, 119, 121, 121]),
            ):
                result = audit(model, path)

        extract.assert_called_once()
        self.assertEqual(result["phase_seconds"]["total"], 121)
        self.assertEqual(result["solver_status"], "FEASIBLE")
        self.assertEqual(result["outcome"], "TIMEOUT")
        self.assertEqual(result["timeout_source"], "run")
        self.assertIsNone(result["objective"])
        self.assertEqual(model.get_best_solution(), [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--test", action="store_true")
    operation.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    operation.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=[sys.argv[0]], verbosity=2)
    elif args.worker:
        result = audit(AuditedMILP(MAX_RUN_SECONDS, args.worker), args.worker)
        print(json.dumps(result, allow_nan=False))
    else:
        run_instances(args.output)
