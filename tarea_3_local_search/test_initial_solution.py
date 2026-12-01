"""Tests for the feasible construction in ``metaheuristic.py`` (section 2): feasible construction or explicit failure.

Feasibility is always re-checked OUTSIDE the construction code, twice:
``validate_schedule`` and a small hand-written checker (``assert_feasible``)
that does not share code with either the constructor or the evaluator.

The seven public instances are looked up (in this order) in the environment
variable ``NURSE_INSTANCES`` (a .zip or a directory), ``public_instances.zip``,
``public_instances/``, ``problem_instances/public_instances.zip`` and
``problem_instances/``, relative to this file.
"""

import copy
import json
import os
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import metaheuristic
from hand_cases import CASES, OFF
from metaheuristic import construct_initial_schedule, cover_day
from schedule_evaluator import ValidationResult, validate_schedule

HERE = Path(__file__).parent
EXPECTED_STRUCTURAL_FAILURES = {
    "H03_hard_zero_demand_still_needs_coverage",  # 1 nurse for 2 shifts
    "H05_hard_unqualified_does_not_cover",        # nobody holds HeadNurse
}


def public_instances():
    options = [os.environ.get("NURSE_INSTANCES"), "public_instances.zip", "public_instances",
               "problem_instances/public_instances.zip", "problem_instances"]
    for option in filter(None, options):
        path = Path(option) if Path(option).is_absolute() else HERE / option
        if path.is_file() and zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                return {Path(n).stem: json.loads(archive.read(n))
                        for n in sorted(archive.namelist())
                        if n.endswith(".json") and "__MACOSX" not in n}
        if path.is_dir():
            files = sorted(path.rglob("*.json"))
            if files:
                return {f.stem: json.loads(f.read_text("utf-8")) for f in files}
    return {}


def assert_feasible(test, schedule, instance):
    """Independent hard-rule checker (dimensions, skills, coverage, one cell per day)."""
    days = instance["number_of_days"]
    nurses, shifts = instance["nurses"], instance["shifts"]
    test.assertEqual(len(schedule), len(nurses), "one row per nurse")
    ids = {s["shift_id"]: s["needed_skill"] for s in shifts}
    for n, row in enumerate(schedule):
        test.assertEqual(len(row), days, f"nurse {n}: one cell per day")
        for d, cell in enumerate(row):
            test.assertIsInstance(cell, str)
            if cell != OFF:  # a cell holds ONE shift id, so one shift per nurse and day
                test.assertIn(cell, ids, f"nurse {n} day {d}: unknown shift")
                test.assertIn(ids[cell], nurses[n]["skills"], f"nurse {n} day {d}: not qualified")
    for d in range(days):
        for shift_id, skill in ids.items():
            test.assertTrue(
                any(schedule[n][d] == shift_id and skill in nurses[n]["skills"]
                    for n in range(len(nurses))),
                f"day {d}: shift {shift_id} uncovered")
    validation = validate_schedule(schedule, instance)
    test.assertTrue(validation.feasible, validation.violations)


def tiny_instance(shift_skills, nurse_skills, days=3, demand=1):
    """Minimal real-format instance: shift i needs shift_skills[i]; nurse j has nurse_skills[j]."""
    skills = sorted(set(shift_skills) | {s for ns in nurse_skills for s in ns})
    nurse = lambda i, ns: {
        "nurse_id": i, "skills": list(ns), "days_off_requests": [], "shift_off_requests": [],
        "max_assignments": days, "min_assignments": 0, "min_consecutive_days": 0,
        "max_consecutive_days": days, "max_consecutive_free_days": days,
        "min_consecutive_free_days": 0, "complete_weekends": False,
        "same_shift_weekend": False, "unwanted_patterns": []}
    return {"number_of_days": days, "skills": skills,
            "shifts": [{"shift_id": f"S{i}", "needed_skill": k, "demand": [demand] * days}
                       for i, k in enumerate(shift_skills)],
            "nurses": [nurse(i, ns) for i, ns in enumerate(nurse_skills)]}


class SmallInstanceTests(unittest.TestCase):
    def test_every_small_case_is_constructed_or_diagnosed(self):
        for case in CASES:
            with self.subTest(case=case.case_id):
                result = construct_initial_schedule(case.instance, evaluate=True)
                if case.case_id in EXPECTED_STRUCTURAL_FAILURES:
                    self.assertFalse(result.success)
                    self.assertIsNone(result.schedule)
                    self.assertTrue(result.diagnostics)
                    self.assertTrue(all(d.proven_infeasible for d in result.diagnostics))
                else:
                    self.assertTrue(result.success, result.failure_reason)
                    assert_feasible(self, result.schedule, case.instance)
                    self.assertEqual(result.evaluation.total_penalty,
                                     sum(result.evaluation.penalties.values()))

    def test_diagnostics_name_the_hall_violation(self):
        by_id = {c.case_id: c for c in CASES}
        one_nurse = construct_initial_schedule(
            by_id["H03_hard_zero_demand_still_needs_coverage"].instance)
        diag = one_nurse.diagnostics[0]
        self.assertEqual(diag.shifts, ("E", "L"))
        self.assertEqual(diag.qualified_nurses, (0,))
        self.assertEqual(diag.days, (0, 1, 2))
        self.assertIn("coverage impossible", one_nurse.failure_reason)

        nobody = construct_initial_schedule(
            by_id["H05_hard_unqualified_does_not_cover"].instance)
        self.assertEqual(nobody.diagnostics[0].shifts, ("H",))
        self.assertEqual(nobody.diagnostics[0].qualified_nurses, ())

    def test_failure_is_explicit_and_never_a_schedule(self):
        result = construct_initial_schedule(tiny_instance(["A", "B"], [["A"]]))
        self.assertFalse(result.success)
        self.assertIsNone(result.schedule)
        self.assertIsNone(result.validation)
        self.assertIsNone(result.evaluation)
        self.assertIsNotNone(result.failure_reason)

    def test_phase_one_alone_covers_each_slot_exactly_once(self):
        instance = tiny_instance(["A", "B", "A"], [["A", "B"], ["A"], ["A", "B"], ["B"]], days=4)
        result = construct_initial_schedule(instance, fill_to_demand=False)
        self.assertTrue(result.success, result.failure_reason)
        assert_feasible(self, result.schedule, instance)
        self.assertEqual(result.stats["coverage_assignments"], 4 * 3)
        self.assertEqual(sum(c != OFF for row in result.schedule for c in row), 12)
        for day in range(4):
            cells = [row[day] for row in result.schedule if row[day] != OFF]
            self.assertEqual(sorted(cells), ["S0", "S1", "S2"])

    def test_scarcest_shift_is_served_first_and_specialists_before_flexible(self):
        # S1 (needs B) has a single candidate (nurse 0); S0 (needs A) has two.
        # Nurse 0 is the flexible one (A and B): it must be kept for S1.
        instance = tiny_instance(["A", "B"], [["A", "B"], ["A"]], days=1)
        result = construct_initial_schedule(instance, fill_to_demand=False)
        self.assertEqual(result.schedule, [["S1"], ["S0"]])

    def test_scarcity_order_matters_for_plain_greedy(self):
        # S0 (needs A) can only be done by nurse 0, who is also one of the two
        # candidates of S2.  Serving S0 FIRST keeps nurse 0 for it; serving the
        # shifts with more candidates first would hand nurse 0 to S2 and strand S0.
        instance = tiny_instance(["A", "B", "C"], [["C", "A"], ["B", "C"], ["B"]], days=1)
        result = construct_initial_schedule(instance, use_augmenting=False, fill_to_demand=False)
        self.assertTrue(result.success, result.failure_reason)
        self.assertEqual(result.stats["augmentations"], 0)
        self.assertEqual(result.schedule, [["S0"], ["S2"], ["S1"]])

    def test_input_instance_is_not_modified(self):
        instance = copy.deepcopy(CASES[0].instance)
        snapshot = copy.deepcopy(instance)
        construct_initial_schedule(instance)
        self.assertEqual(instance, snapshot)

    def test_malformed_instances_raise_value_error(self):
        broken = copy.deepcopy(CASES[0].instance)
        del broken["shifts"]
        with self.assertRaises(ValueError):
            construct_initial_schedule(broken)
        broken = copy.deepcopy(CASES[0].instance)
        broken["shifts"][0]["demand"] = [1]
        with self.assertRaises(ValueError):
            construct_initial_schedule(broken)


class NoCandidatePolicyTests(unittest.TestCase):
    # shift E needs D, L needs A, N needs B.  Nurses: 0={B,D}  1={A,B}  2={A,C,D}.
    # Every shift has 2 candidates and every nurse qualifies for 2 shifts, so the
    # plain greedy rule ties everywhere, picks nurse 0 for E and 1 for L and then
    # finds N (candidates 0 and 1) with nobody free.  A matching exists:
    # E-2, L-1, N-0, which the augmenting step finds by moving E from 0 to 2.
    INSTANCE = {
        **tiny_instance(["D", "A", "B"], [["B", "D"], ["A", "B"], ["A", "C", "D"]]),
    }

    def test_plain_greedy_gets_stuck_but_reports_it_honestly(self):
        result = construct_initial_schedule(self.INSTANCE, use_augmenting=False,
                                            fill_to_demand=False)
        self.assertFalse(result.success)
        self.assertIsNone(result.schedule)
        diag = result.diagnostics[0]
        self.assertFalse(diag.proven_infeasible)  # stuck != infeasible
        self.assertEqual(diag.shifts, ("S2",))
        self.assertIn(0, diag.days)

    def test_augmenting_step_recovers_a_feasible_schedule(self):
        result = construct_initial_schedule(self.INSTANCE, use_augmenting=True,
                                            fill_to_demand=False)
        self.assertTrue(result.success, result.failure_reason)
        self.assertGreaterEqual(result.stats["augmentations"], 1)
        assert_feasible(self, result.schedule, self.INSTANCE)
        self.assertEqual([row[0] for row in result.schedule], ["S2", "S1", "S0"])

    def test_cover_day_on_an_abstract_graph(self):
        key = lambda nurse, shift: nurse
        # Greedy gives nurse 0 to shift 0, then shift 1 (only nurse 0) is stuck.
        matching, failures, used = cover_day([0, 1], {0: [0, 1], 1: [0]}, key, False)
        self.assertEqual(len(failures), 1)
        matching, failures, used = cover_day([0, 1], {0: [0, 1], 1: [0]}, key, True)
        self.assertEqual((matching, failures, used), ({0: 1, 1: 0}, [], 1))
        # Hall violation: two shifts, one common nurse.
        matching, failures, used = cover_day([0, 1], {0: [0], 1: [0]}, key, True)
        self.assertEqual(len(failures), 1)
        self.assertEqual((failures[0].shifts, failures[0].nurses, failures[0].proven),
                         ((0, 1), (0,), True))

    def test_validator_is_not_bypassed(self):
        fake = ValidationResult(False, ("forced violation",))
        with mock.patch.object(metaheuristic, "validate_schedule", return_value=fake):
            result = construct_initial_schedule(CASES[0].instance)
        self.assertFalse(result.success)
        self.assertIsNone(result.schedule)
        self.assertIn("validator rejected", result.failure_reason)


class PublicInstanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.instances = public_instances()

    def setUp(self):
        if len(self.instances) != 7:
            self.fail("The 7 public instances were not found (found "
                      f"{len(self.instances)}); set NURSE_INSTANCES to the zip or folder.")

    def test_seven_instances_get_a_validated_feasible_schedule(self):
        for name, instance in self.instances.items():
            with self.subTest(instance=name):
                result = construct_initial_schedule(instance, evaluate=True)
                self.assertTrue(result.success, result.failure_reason)
                assert_feasible(self, result.schedule, instance)
                self.assertLess(result.total_seconds, 5.0)
                self.assertGreater(result.seconds, 0.0)
                self.assertTrue(result.validation.feasible)
                self.assertEqual(result.evaluation.total_penalty,
                                 sum(result.evaluation.penalties.values()))

    def test_plain_greedy_is_already_enough_on_the_public_instances(self):
        for name, instance in self.instances.items():
            with self.subTest(instance=name):
                result = construct_initial_schedule(instance, use_augmenting=False)
                self.assertTrue(result.success, result.failure_reason)
                self.assertEqual(result.stats["augmentations"], 0)

    def test_no_nurse_exceeds_the_contract_maximum_and_fill_honours_requests(self):
        for name, instance in self.instances.items():
            with self.subTest(instance=name):
                base = construct_initial_schedule(instance, fill_to_demand=False)
                full = construct_initial_schedule(instance)
                for n, nurse in enumerate(instance["nurses"]):
                    worked = sum(c != OFF for c in full.schedule[n])
                    self.assertLessEqual(worked, nurse["max_assignments"])
                    for d in range(instance["number_of_days"]):
                        if base.schedule[n][d] == OFF and full.schedule[n][d] != OFF:
                            self.assertNotIn(d, nurse["days_off_requests"])
                            self.assertNotIn({"day": d, "shift_type": full.schedule[n][d]},
                                             nurse["shift_off_requests"])

    def test_default_run_is_deterministic(self):
        instance = self.instances["01"]
        first = construct_initial_schedule(instance)
        second = construct_initial_schedule(instance)
        self.assertEqual(first.schedule, second.schedule)

    def test_seeds_are_reproducible_diverse_and_always_feasible(self):
        instance = self.instances["01"]
        outputs = []
        for seed in range(8):
            a = construct_initial_schedule(instance, seed=seed)
            b = construct_initial_schedule(instance, seed=seed)
            self.assertTrue(a.success, a.failure_reason)
            assert_feasible(self, a.schedule, instance)
            self.assertEqual(a.schedule, b.schedule)
            outputs.append(json.dumps(a.schedule))
        self.assertGreater(len(set(outputs)), 1)


if __name__ == "__main__":
    unittest.main()
