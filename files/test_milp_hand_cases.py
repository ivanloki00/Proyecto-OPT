"""Cross-check the MILP objective against the hand-calculated totals.

Each FEASIBLE hand case is loaded into the MILP, the schedule is fixed with
equality constraints, and the optimal objective must equal the hand-computed
total (= evaluator total).  Skipped when OR-Tools is not installed.
"""
import json
import os
import tempfile
import unittest

try:
    from ortools.linear_solver import pywraplp
    from milp import MILP
except ImportError:  # pragma: no cover
    pywraplp = None

from hand_cases import CASES


@unittest.skipIf(pywraplp is None, "OR-Tools is required for the MILP cross-check")
class MILPAgainstHandCasesTests(unittest.TestCase):
    def _fixed_objective(self, case):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json",
                                         delete=False) as handle:
            json.dump(case.instance, handle)
            path = handle.name
        try:
            model = MILP(10, path, solver_type="SCIP")
            model.read_problem_instance(path)
            solver = pywraplp.Solver.CreateSolver("SCIP")
            model._create_decision_variables(solver)
            model._add_uniqueness_constraints(solver)
            model._add_coverage_constraints(solver)
            model._add_demand_deviation_variables(solver)
            model._add_assignment_deviation_variables(solver)
            model._add_streak_penalty_variables(solver)
            model._add_weekend_penalty_terms(solver)
            model._add_preference_terms(solver)
            for n, nurse_row in enumerate(case.schedule):
                for day, assigned in enumerate(nurse_row):
                    for shift in case.instance["shifts"]:
                        var = model.variables.get((n, day, shift["shift_id"]))
                        if var is None:
                            # The MILP prunes variables of unqualified nurses:
                            # such an assignment cannot even be represented.
                            if assigned == shift["shift_id"]:
                                return "UNREPRESENTABLE", None
                            continue
                        solver.Add(var == int(assigned == shift["shift_id"]))
            model._set_objective(solver)
            status = solver.Solve()
            return status, solver.Objective().Value()
        finally:
            os.unlink(path)

    def test_fixed_feasible_schedules_reproduce_the_hand_totals(self):
        for case in (c for c in CASES if c.feasible):
            with self.subTest(case=case.case_id):
                status, objective = self._fixed_objective(case)
                self.assertEqual(status, pywraplp.Solver.OPTIMAL)
                self.assertAlmostEqual(objective, case.total, msg=case.manual)

    def test_infeasible_hand_cases_are_infeasible_for_the_milp(self):
        for case in (c for c in CASES if not c.feasible):
            with self.subTest(case=case.case_id):
                status, _ = self._fixed_objective(case)
                self.assertNotEqual(status, pywraplp.Solver.OPTIMAL)


if __name__ == "__main__":
    unittest.main()
