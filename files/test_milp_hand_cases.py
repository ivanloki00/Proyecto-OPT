"""Run the MILP on fixed schedules and compare costs with manual calculations."""
import json
import os
import tempfile
import unittest

try:
    from ortools.linear_solver import pywraplp
    from milp import MILP
except ImportError:  # pragma: no cover
    pywraplp = None
    MILP = None

from hand_cases import CASES, OFF
from schedule_evaluator import evaluate_schedule


class FixedScheduleMILP(MILP or object):
    def __init__(self, path, schedule):
        super().__init__(10, path, solver_type="SCIP")
        self.schedule = schedule
        self.unqualified = False

    def _create_decision_variables(self, solver):
        super()._create_decision_variables(solver)
        for nurse, row in enumerate(self.schedule):
            for day, assigned in enumerate(row):
                if assigned != OFF and (nurse, day, assigned) not in self.variables:
                    self.unqualified = True
        for (nurse, day, shift), variable in self.variables.items():
            value = int(self.schedule[nurse][day] == shift)
            variable.SetBounds(value, value)

    def _extract_solution(self):
        self.streak_costs = {
            family: sum(indicator.solution_value() * weight for indicator, weight in terms)
            for family, terms in self.streak_terms.items()
        }
        return super()._extract_solution()

    def _build_model(self, deadline):
        self.solver = super()._build_model(deadline)
        return self.solver


@unittest.skipIf(pywraplp is None, "OR-Tools is required for the MILP cross-check")
class MILPAgainstHandCasesTests(unittest.TestCase):
    def _solve_fixed(self, case):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json",
                                         delete=False) as handle:
            json.dump(case.instance, handle)
            path = handle.name
        try:
            model = FixedScheduleMILP(path, case.schedule)
            model.run()
            return model
        finally:
            os.unlink(path)

    def test_fixed_feasible_schedules_reproduce_total_and_streak_costs(self):
        for case in (c for c in CASES if c.feasible):
            with self.subTest(case=case.case_id):
                model = self._solve_fixed(case)
                self.assertFalse(model.unqualified)
                self.assertEqual(model.solver_status, pywraplp.Solver.OPTIMAL)
                self.assertEqual(model.get_best_solution(), [list(row) for row in case.schedule])
                self.assertAlmostEqual(model.objective_value, case.total, msg=case.manual)
                self.assertAlmostEqual(model.solver.Objective().Value(), case.total, msg=case.manual)
                evaluated = evaluate_schedule(case.schedule, case.instance)
                for family in ("working_streaks", "free_streaks"):
                    with self.subTest(family=family):
                        expected = case.full_penalties[family]
                        self.assertEqual(evaluated.penalties[family], expected)
                        self.assertAlmostEqual(model.streak_costs[family], expected, msg=case.manual)

    def test_reported_cost_with_slack_in_assignment_penalty(self):
        case = next(c for c in CASES if c.case_id.startswith("H01_"))

        class FixedWithSlack(FixedScheduleMILP):
            def _add_assignment_deviation_variables(self, solver):
                super()._add_assignment_deviation_variables(solver)
                solver.Add(self.assignment_deviations[0] >= case.total + 0.5)

        path = os.path.join(os.path.dirname(__file__), "hand_case_fixtures", case.case_id + ".json")
        model = FixedWithSlack(path, case.schedule)
        model.run()
        self.assertEqual(model.solver_status, pywraplp.Solver.OPTIMAL)
        evaluated = evaluate_schedule(model.get_best_solution(), case.instance)
        self.assertGreater(model.solver.Objective().Value(), evaluated.total_penalty)
        self.assertEqual(model.objective_value, evaluated.total_penalty)

    def test_invalid_hand_schedules_fail_coverage_or_skill(self):
        for case in (c for c in CASES if not c.feasible):
            with self.subTest(case=case.case_id):
                model = self._solve_fixed(case)
                self.assertEqual(
                    model.unqualified,
                    any("lacks" in violation for violation in case.violations),
                )
                if any("no qualified nurse" in violation for violation in case.violations):
                    self.assertEqual(model.solver_status, pywraplp.Solver.INFEASIBLE)


if __name__ == "__main__":
    unittest.main()
