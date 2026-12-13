"""Tests for ``schedule_evaluator`` driven by hand-calculated cases.

The expected values live in ``hand_cases.py`` together with the manual
calculation of each one.  These tests check, separately:
  * hard constraints  -> ``feasible`` and the exact ``violations``;
  * soft penalties    -> the full nine-component breakdown, not just the total;
  * the total         -> sum of the breakdown, or ``inf`` when infeasible.
"""

import json
import math
import unittest
from pathlib import Path

import hand_cases
from hand_cases import CASES, INSTANCE_KEYS, NURSE_KEYS, OFF, PENALTY_KEYS, SHIFT_KEYS
from schedule_evaluator import evaluate_schedule, validate_schedule, weekend_pairs

FIXTURES = Path(__file__).parent / "hand_case_fixtures"


class HandCalculatedCaseTests(unittest.TestCase):
    def test_every_case_matches_its_manual_calculation(self):
        for case in CASES:
            with self.subTest(case=case.case_id):
                result = evaluate_schedule(case.schedule, case.instance)
                msg = f"\n{case.title}\n--- manual calculation ---\n{case.manual}"
                self.assertEqual(result.feasible, case.feasible, msg)
                self.assertEqual(tuple(result.violations), case.violations, msg)
                self.assertEqual(dict(result.penalties), case.full_penalties, msg)
                self.assertEqual(result.total_penalty, case.total, msg)

    def test_hard_violations_are_separate_from_soft_penalties(self):
        for case in CASES:
            with self.subTest(case=case.case_id):
                validation = validate_schedule(case.schedule, case.instance)
                self.assertEqual(validation.feasible, case.feasible)
                self.assertEqual(tuple(validation.violations), case.violations)
                result = evaluate_schedule(case.schedule, case.instance)
                if case.feasible:
                    self.assertEqual(result.violations, ())
                    self.assertEqual(result.total_penalty, sum(result.penalties.values()))
                else:
                    # Soft terms are still reported for diagnosis, but the
                    # total is infinite so the schedule can never be ranked.
                    self.assertEqual(result.total_penalty, math.inf)
                    self.assertEqual(set(result.penalties), set(PENALTY_KEYS))

    def test_breakdown_has_exactly_the_nine_components(self):
        for case in CASES:
            with self.subTest(case=case.case_id):
                result = evaluate_schedule(case.schedule, case.instance)
                self.assertEqual(tuple(result.penalties), PENALTY_KEYS)

    def test_suite_covers_the_required_scenarios(self):
        feasible = [c for c in CASES if c.feasible]
        infeasible = [c for c in CASES if not c.feasible]
        self.assertTrue(any(c.total == 0 for c in feasible), "feasible zero-penalty reference")
        covered = {key for c in feasible for key, value in c.penalties.items() if value}
        self.assertEqual(covered, set(PENALTY_KEYS), "every penalty category is exercised")
        text = " ".join(v for c in infeasible for v in c.violations)
        self.assertIn("no qualified nurse", text)  # coverage
        self.assertIn("lacks", text)               # skill
        # Isolation: every single-category case fires exactly one component.
        for case in CASES:
            if case.case_id.startswith("S") and case.penalties:
                expected_one = case.case_id not in ("S12_weekend_rules_are_independent",)
                if expected_one:
                    self.assertEqual(len(case.penalties), 1, case.case_id)


class InstanceFormatTests(unittest.TestCase):
    def test_instances_use_the_real_json_format(self):
        for case in CASES:
            with self.subTest(case=case.case_id):
                inst = case.instance
                self.assertEqual(set(inst), INSTANCE_KEYS)
                for shift in inst["shifts"]:
                    self.assertEqual(set(shift), SHIFT_KEYS)
                    self.assertEqual(len(shift["demand"]), inst["number_of_days"])
                    self.assertIn(shift["needed_skill"], inst["skills"])
                for nurse in inst["nurses"]:
                    self.assertEqual(set(nurse), NURSE_KEYS)
                self.assertEqual(json.loads(json.dumps(inst)), inst)

    def test_fixture_files_are_in_sync_with_the_case_definitions(self):
        # Regenerate with:  python hand_cases.py
        for case in CASES:
            with self.subTest(case=case.case_id):
                instance_file = FIXTURES / f"{case.case_id}.json"
                expected_file = FIXTURES / f"{case.case_id}.expected.json"
                self.assertTrue(instance_file.exists(), "run `python hand_cases.py`")
                self.assertEqual(json.loads(instance_file.read_text("utf-8")), case.instance)
                self.assertEqual(
                    json.loads(expected_file.read_text("utf-8")),
                    json.loads(json.dumps(hand_cases.expected_dict(case))),
                )


class WeekendPairTests(unittest.TestCase):
    def test_weekend_pairs_by_horizon_length(self):
        # Day 0 is Monday: a pair needs both Saturday and Sunday inside the horizon.
        self.assertEqual(weekend_pairs(5), [])
        self.assertEqual(weekend_pairs(6), [])
        self.assertEqual(weekend_pairs(7), [(5, 6)])
        self.assertEqual(weekend_pairs(13), [(5, 6)])
        self.assertEqual(weekend_pairs(14), [(5, 6), (12, 13)])
        self.assertEqual(weekend_pairs(28), [(5, 6), (12, 13), (19, 20), (26, 27)])


class InputErrorTests(unittest.TestCase):
    """Malformed input raises ValueError; it is NOT a hard-constraint violation."""

    def setUp(self):
        self.case = next(c for c in CASES if c.case_id == "S01_demand_under_and_over")

    def _copy(self):
        return json.loads(json.dumps(self.case.instance)), [list(r) for r in self.case.schedule]

    def test_wrong_number_of_rows(self):
        inst, sched = self._copy()
        with self.assertRaises(ValueError):
            evaluate_schedule(sched[:1], inst)

    def test_wrong_row_length(self):
        inst, sched = self._copy()
        sched[0] = sched[0][:-1]
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)

    def test_unknown_shift_id(self):
        inst, sched = self._copy()
        sched[0][0] = "X"
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)

    def test_one_cell_cannot_hold_two_shifts(self):
        # Uniqueness per nurse and day is structural in the external format:
        # a combined id such as "E-L" is simply an unknown shift.
        inst, sched = self._copy()
        sched[0][0] = "E-L"
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)

    def test_demand_with_wrong_length_or_negative_value(self):
        inst, sched = self._copy()
        inst["shifts"][0]["demand"] = [1, 1]
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)
        inst["shifts"][0]["demand"] = [1, -1, 1]
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)

    def test_duplicate_shift_id_and_bad_horizon(self):
        inst, sched = self._copy()
        inst["shifts"].append(dict(inst["shifts"][0]))
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)
        inst, sched = self._copy()
        inst["number_of_days"] = 0
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)

    def test_inconsistent_contract_limits(self):
        for key_min, key_max in (
            ("min_assignments", "max_assignments"),
            ("min_consecutive_days", "max_consecutive_days"),
            ("min_consecutive_free_days", "max_consecutive_free_days"),
        ):
            with self.subTest(limit=key_min):
                inst, sched = self._copy()
                inst["nurses"][1][key_min] = 3
                inst["nurses"][1][key_max] = 2
                with self.assertRaises(ValueError):
                    evaluate_schedule(sched, inst)

    def test_empty_unwanted_pattern(self):
        inst, sched = self._copy()
        inst["nurses"][1]["unwanted_patterns"] = [""]
        with self.assertRaises(ValueError):
            evaluate_schedule(sched, inst)


class DaysOffOutsideHorizonCharacterizationTests(unittest.TestCase):
    """Pin the CURRENT behaviour of days_off_requests outside [0, D-1].

    Unlike shift_off_requests (silently ignored when out of range), days_off
    indexes the schedule row directly, so a day >= D raises IndexError and a
    negative day wraps around (Python indexing).  Real instances never contain
    such values; these tests only make the asymmetry visible so that a future
    change (e.g. ignoring or rejecting out-of-range days) is a conscious one.
    """

    def _case(self, days_off):
        base = next(c for c in CASES if c.case_id == "S16_days_off_requests_at_both_boundaries")
        inst = json.loads(json.dumps(base.instance))
        inst["nurses"][1]["days_off_requests"] = days_off
        return inst, base.schedule

    def test_day_equal_to_horizon_raises_index_error(self):
        inst, sched = self._case([7])
        with self.assertRaises(IndexError):
            evaluate_schedule(sched, inst)

    def test_negative_day_wraps_to_the_end_of_the_row(self):
        # n1 works day 6 (the last day), so a request for day -1 counts as day 6.
        inst, sched = self._case([-1])
        self.assertEqual(evaluate_schedule(sched, inst).penalties["days_off"], 1)


if __name__ == "__main__":
    unittest.main()
