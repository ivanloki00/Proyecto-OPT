"""Issue #19: tournament-facing MILP interface and failure-path tests.

Run from repository root:
    PYTHONPATH=files python -m unittest files/test_milp_interface_qa.py -v

Uses a fake solver for status handling; numerical MILP correctness is tested separately.
"""
import inspect
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from ortools.linear_solver import pywraplp
from milp import MILP


class FakeSolver:
    def __init__(self, status, objective=17.0):
        self.status = status
        self.objective = objective
        self.limit_ms = None

    def SetTimeLimit(self, milliseconds):
        self.limit_ms = milliseconds

    def Solve(self):
        return self.status

    def Objective(self):
        return self

    def Value(self):
        return self.objective


class MILPInterfaceQATests(unittest.TestCase):
    def setUp(self):
        instance = {
            "number_of_days": 2,
            "shifts": [{"shift_id": "E", "needed_skill": "Nurse", "demand": [1, 1]}],
            "nurses": [{
                "nurse_id": 0, "skills": ["Nurse"],
                "min_assignments": 2, "max_assignments": 2,
                "min_consecutive_days": 1, "max_consecutive_days": 2,
                "min_consecutive_free_days": 1, "max_consecutive_free_days": 2,
                "complete_weekends": False, "same_shift_weekend": False,
                "unwanted_patterns": [], "days_off_requests": [],
                "shift_off_requests": [],
            }],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".json", delete=False
        ) as handle:
            json.dump(instance, handle)
            self.path = handle.name

    def tearDown(self):
        os.unlink(self.path)

    def _model(self, deadline=2):
        return MILP(deadline, self.path, solver_type="SCIP")

    def test_tournament_method_signatures(self):
        self.assertEqual(list(inspect.signature(MILP.run).parameters), ["self"])
        self.assertEqual(list(inspect.signature(MILP.get_best_solution).parameters), ["self"])
        self.assertEqual(list(inspect.signature(MILP.read_problem_instance).parameters),
                         ["self", "problem_path"])
        params = list(inspect.signature(MILP.__init__).parameters.values())
        self.assertEqual([p.name for p in params[:3]],
                         ["self", "time_deadline", "problem_path"])
        self.assertTrue(all(p.default is inspect.Parameter.empty for p in params[:3]))
        self.assertTrue(all(
            p.default is not inspect.Parameter.empty
            for p in params[3:] if p.kind != inspect.Parameter.VAR_KEYWORD
        ))

    def test_getter_is_empty_before_run_and_returns_independent_copy(self):
        model = self._model()
        self.assertEqual(model.get_best_solution(), [])
        model.best_solution = [["E", "OFF"]]
        result = model.get_best_solution()
        result[0][0] = "OFF"
        self.assertEqual(model.get_best_solution(), [["E", "OFF"]])

    def test_only_incumbent_statuses_return_a_schedule(self):
        statuses = {
            "optimal": pywraplp.Solver.OPTIMAL,
            "feasible": pywraplp.Solver.FEASIBLE,
            "infeasible": pywraplp.Solver.INFEASIBLE,
            "unbounded": pywraplp.Solver.UNBOUNDED,
            "abnormal": pywraplp.Solver.ABNORMAL,
            "not_solved": pywraplp.Solver.NOT_SOLVED,
        }
        for name, status in statuses.items():
            with self.subTest(status=name):
                model = self._model()
                fake = FakeSolver(status)
                with mock.patch.object(model, "_build_model", return_value=fake), \
                     mock.patch.object(model, "_extract_solution", return_value=[["E", "E"]]) as extract:
                    model.run()
                self.assertEqual(model.solver_status, status)
                self.assertIsNotNone(fake.limit_ms)
                self.assertGreater(fake.limit_ms, 0)
                self.assertLessEqual(fake.limit_ms, 2000)
                self.assertIsNotNone(model.phase_seconds["total"])
                if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                    extract.assert_called_once()
                    self.assertEqual(model.get_best_solution(), [["E", "E"]])
                    self.assertEqual(model.objective_value, 0.0)
                else:
                    extract.assert_not_called()
                    self.assertEqual(model.get_best_solution(), [])
                    self.assertIsNone(model.objective_value)

    def test_unavailable_solver_is_explicit_failure(self):
        model = self._model()
        with mock.patch.object(pywraplp.Solver, "CreateSolver", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Unable to create solver"):
                model.run()
        self.assertEqual(model.get_best_solution(), [])
        self.assertIsNotNone(model.phase_seconds["total"])

    def test_malformed_json_is_explicit_failure(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{invalid-json")
        model = self._model()
        with self.assertRaises(json.JSONDecodeError):
            model.run()
        self.assertEqual(model.get_best_solution(), [])
        self.assertIsNotNone(model.phase_seconds["total"])

    def test_expired_budget_never_returns_a_solution(self):
        model = self._model(deadline=0)
        with mock.patch.object(model, "_build_model") as build:
            model.run()
        build.assert_not_called()
        self.assertEqual(model.get_best_solution(), [])
        self.assertTrue(model.deadline_reached)

    def test_overrunning_extraction_discards_solution(self):
        model = self._model(deadline=0.03)
        fake = FakeSolver(pywraplp.Solver.OPTIMAL)

        def slow_extract():
            time.sleep(0.05)
            return [["E", "E"]]

        with mock.patch.object(model, "_build_model", return_value=fake), \
             mock.patch.object(model, "_extract_solution", side_effect=slow_extract):
            model.run()
        self.assertTrue(model.deadline_reached)
        self.assertEqual(model.get_best_solution(), [])
        self.assertIsNone(model.objective_value)
        self.assertGreaterEqual(model.phase_seconds["total"], 0.03)


if __name__ == "__main__":
    unittest.main()
