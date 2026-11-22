import json
import os
import tempfile
import unittest

from ortools.linear_solver import pywraplp

from milp import MILP
from schedule_evaluator import OFF, evaluate_schedule


class MILPWeekendTests(unittest.TestCase):
    def _solve_fixed_schedule(self, schedule, complete_weekends, same_shift_weekend):
        number_of_days = len(schedule[0])
        shifts = ["E", "L"]
        demand = {
            shift_id: [
                sum(nurse_schedule[day] == shift_id for nurse_schedule in schedule)
                for day in range(number_of_days)
            ]
            for shift_id in shifts
        }
        nurses = [
            {
                "nurse_id": nurse_index,
                "skills": ["Nurse"],
                "min_assignments": 0,
                "max_assignments": number_of_days,
                "min_consecutive_days": 0,
                "max_consecutive_days": number_of_days,
                "min_consecutive_free_days": 0,
                "max_consecutive_free_days": number_of_days,
                "complete_weekends": complete_weekends if nurse_index == 0 else False,
                "same_shift_weekend": same_shift_weekend if nurse_index == 0 else False,
                "unwanted_patterns": [],
                "days_off_requests": [],
                "shift_off_requests": [],
            }
            for nurse_index in range(len(schedule))
        ]
        instance = {
            "number_of_days": number_of_days,
            "shifts": [
                {
                    "shift_id": shift_id,
                    "needed_skill": "Nurse",
                    "demand": demand[shift_id],
                }
                for shift_id in shifts
            ],
            "nurses": nurses,
        }

        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".json", delete=False
        ) as instance_file:
            json.dump(instance, instance_file)
            instance_path = instance_file.name

        try:
            model = MILP(10, instance_path, solver_type="SCIP")
            model.read_problem_instance(instance_path)
            solver = pywraplp.Solver.CreateSolver("SCIP")
            self.assertIsNotNone(solver, "SCIP must be available for the MILP tests")
            model._create_decision_variables(solver)
            model._add_uniqueness_constraints(solver)
            model._add_coverage_constraints(solver)
            model._add_demand_deviation_variables(solver)
            model._add_assignment_deviation_variables(solver)
            model._add_streak_penalty_variables(solver)
            model._add_weekend_penalty_terms(solver)
            model._add_preference_terms(solver)

            for nurse_index, nurse_schedule in enumerate(schedule):
                for day, assigned_shift in enumerate(nurse_schedule):
                    for shift_id in shifts:
                        variable = model.variables[nurse_index, day, shift_id]
                        solver.Add(variable == int(assigned_shift == shift_id))

            model._set_objective(solver)
            result = solver.Solve()
            self.assertEqual(result, pywraplp.Solver.OPTIMAL)
            evaluation = evaluate_schedule(schedule, instance)
            self.assertTrue(evaluation.feasible)
            return evaluation, solver.Objective().Value()
        finally:
            os.unlink(instance_path)

    def test_weekend_flags_and_assignments_match_evaluator(self):
        weekend_assignments = [
            (OFF, OFF),
            ("E", OFF),
            (OFF, "E"),
            ("E", "E"),
            ("E", "L"),
        ]
        flag_combinations = [
            (False, False),
            (True, False),
            (False, True),
            (True, True),
        ]

        for saturday_sunday in weekend_assignments:
            for complete, same_shift in flag_combinations:
                with self.subTest(
                    assignments=saturday_sunday,
                    complete_weekends=complete,
                    same_shift_weekend=same_shift,
                ):
                    schedule = [
                        [OFF] * 7,
                        ["E"] * 7,
                        ["L"] * 7,
                    ]
                    schedule[0][5:7] = saturday_sunday
                    evaluation, objective = self._solve_fixed_schedule(
                        schedule, complete, same_shift
                    )

                    expected_complete = int(
                        complete
                        and (
                            (saturday_sunday[0] == OFF)
                            != (saturday_sunday[1] == OFF)
                        )
                    )
                    expected_same_shift = int(
                        same_shift
                        and saturday_sunday[0] != OFF
                        and saturday_sunday[1] != OFF
                        and saturday_sunday[0] != saturday_sunday[1]
                    )
                    self.assertEqual(
                        evaluation.penalties["complete_weekends"],
                        expected_complete,
                    )
                    self.assertEqual(
                        evaluation.penalties["same_shift_weekends"],
                        expected_same_shift,
                    )
                    self.assertAlmostEqual(objective, expected_complete + expected_same_shift)

    def test_consecutive_weekends_and_incomplete_horizon_edge(self):
        schedule = [
            [OFF] * 16,
            ["E"] * 16,
            ["L"] * 16,
        ]
        schedule[0][5:7] = ["E", OFF]
        schedule[0][12:14] = ["E", "L"]
        schedule[0][14:16] = ["E", OFF]
        evaluation, objective = self._solve_fixed_schedule(schedule, True, True)

        self.assertEqual(evaluation.penalties["complete_weekends"], 1)
        self.assertEqual(evaluation.penalties["same_shift_weekends"], 1)
        self.assertAlmostEqual(objective, 2)

        incomplete_schedule = [
            [OFF] * 13,
            ["E"] * 13,
            ["L"] * 13,
        ]
        incomplete_schedule[0][5:7] = ["E", OFF]
        incomplete_schedule[0][12] = "E"
        evaluation, objective = self._solve_fixed_schedule(
            incomplete_schedule, True, True
        )

        self.assertEqual(evaluation.penalties["complete_weekends"], 1)
        self.assertEqual(evaluation.penalties["same_shift_weekends"], 0)
        self.assertAlmostEqual(objective, 1)

    def test_horizon_without_a_complete_weekend_has_no_weekend_cost(self):
        schedule = [
            [OFF] * 5,
            ["E"] * 5,
            ["L"] * 5,
        ]
        evaluation, objective = self._solve_fixed_schedule(schedule, True, True)

        self.assertEqual(evaluation.penalties["complete_weekends"], 0)
        self.assertEqual(evaluation.penalties["same_shift_weekends"], 0)
        self.assertAlmostEqual(objective, 0)


if __name__ == "__main__":
    unittest.main()
