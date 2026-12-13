"""Tests for ``metaheuristic.Metaheuristic``: reproducibility, deadlines, termination.

Deadline behaviour is tested with a FAKE CLOCK (every call advances time by a fixed
tick) so it is exact and fast.  The arithmetic is written next to each test.  A few
tests use the real clock to check the end-to-end bound (total time <= budget).
"""

import hashlib
import inspect
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import metaheuristic
from hand_cases import CASES, OFF
from metaheuristic import (MAX_RUN_SECONDS, PARAMETER_DOCS, Metaheuristic, parameter_defaults,
                           parameters_markdown)
from schedule_evaluator import ValidationResult, evaluate_schedule, validate_schedule
from test_initial_solution import assert_feasible, public_instances

HERE = Path(__file__).parent


class FakeClock:
    """Each call returns the current time and then advances it by ``tick``."""

    def __init__(self, tick):
        self.now, self.tick, self.calls = 0.0, tick, 0

    def __call__(self):
        value = self.now
        self.now += self.tick
        self.calls += 1
        return value


class Files:
    """Writes the instances used by the tests to a temporary directory."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        cls.instance = public_instances()
        if len(cls.instance) != 7:
            raise AssertionError("The 7 public instances were not found; set NURSE_INSTANCES")
        cls.path01 = cls._write(base, "01", cls.instance["01"])
        by_id = {c.case_id: c.instance for c in CASES}
        cls.path_infeasible = cls._write(base, "inf", by_id["H03_hard_zero_demand_still_needs_coverage"])

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @staticmethod
    def _write(base, name, instance):
        path = base / f"{name}.json"
        path.write_text(json.dumps(instance), encoding="utf-8")
        return str(path)


def penalty(schedule, instance):
    result = evaluate_schedule(schedule, instance)
    assert result.feasible
    return result.total_penalty


# ---------------------------------------------------------------------------
class ParameterDocumentationTests(unittest.TestCase):
    def test_every_parameter_is_documented_and_every_doc_is_a_parameter(self):
        documented = {d.name for d in PARAMETER_DOCS}
        self.assertEqual(documented, set(parameter_defaults()))
        self.assertEqual(len(documented), len(PARAMETER_DOCS))  # no duplicates
        for doc in PARAMETER_DOCS:
            for text in (doc.valid_range, doc.effect, doc.evidence):
                self.assertTrue(text.strip(), doc.name)

    def test_status_labels_are_honest(self):
        # No value may be called "selected"/"optimal"/"best" before the tuning task (#6).
        for doc in PARAMETER_DOCS:
            self.assertIn(doc.status, {"provisional", "exploratory", "by_design"}, doc.name)
            text = " ".join((doc.effect, doc.evidence)).lower()
            for word in ("optimal", "optimum", "best value", "selected"):
                self.assertNotIn(word, text, f"{doc.name}: unqualified claim '{word}'")

    def test_evidence_placeholders_were_replaced(self):
        for doc in PARAMETER_DOCS:
            self.assertNotIn("EVIDENCE_", doc.evidence)

    def test_markdown_file_is_in_sync_with_the_code(self):
        path = HERE / "PARAMETERS.md"
        self.assertTrue(path.exists(), "run: python metaheuristic.py --write-params-md")
        self.assertEqual(path.read_text(encoding="utf-8"), parameters_markdown())

    def test_defaults_are_accepted_by_the_validation(self):
        Metaheuristic(10, "unused.json")  # constructor accepts all defaults

    def test_invalid_parameters_are_rejected(self):
        bad = [dict(swap_probability=1.5), dict(swap_probability=-0.1), dict(tolerance=-1),
               dict(max_iterations=0), dict(stagnation_limit=0), dict(safety_margin=-1)]
        for options in bad:
            with self.subTest(options=options), self.assertRaises(ValueError):
                Metaheuristic(10, "x.json", **options)
        for deadline in (0, -5, "10", None, True):
            with self.subTest(time_deadline=deadline), self.assertRaises(ValueError):
                Metaheuristic(deadline, "x.json")


class InterfaceTests(Files, unittest.TestCase):
    def test_best_is_empty_before_run_and_returns_copies_after(self):
        mh = Metaheuristic(5, self.path01, max_iterations=20)
        self.assertIsNone(mh.get_best_solution())
        mh.run()
        best = mh.get_best_solution()
        snapshot = json.loads(json.dumps(best))
        best[0][0] = "ZZZ"
        self.assertEqual(mh.get_best_solution(), snapshot)

    def test_read_problem_instance_only_reads(self):
        mh = Metaheuristic(5, self.path01)
        mh.read_problem_instance(self.path01)
        self.assertEqual(mh.instance["number_of_days"], 28)
        self.assertIsNone(mh.get_best_solution())  # nothing computed yet
        self.assertIsNone(mh._search)
        self.assertIsNone(mh._initial)

    def test_malformed_instance_file(self):
        bad = Path(self._tmp.name) / "bad.json"
        bad.write_text(json.dumps({"number_of_days": 3}))
        with self.assertRaises(ValueError):
            Metaheuristic(5, str(bad)).run()


class TerminationTests(Files, unittest.TestCase):
    def test_max_iterations(self):
        mh = Metaheuristic(60, self.path01, max_iterations=75)
        mh.run()
        self.assertEqual(mh.report["stop_reason"], "max_iterations")
        self.assertEqual(mh.report["iterations"], 75)

    def test_stagnation_limit(self):
        mh = Metaheuristic(60, self.path01, stagnation_limit=40, seed=0)
        mh.run()
        self.assertEqual(mh.report["stop_reason"], "stagnation")
        last_improvement = mh._search.history[-1][0]
        self.assertEqual(mh.report["iterations"], last_improvement + 40)

    def test_optimum_reached_stop_with_a_zero_penalty_instance(self):
        from hand_cases import instance, nurse, shift
        zero = instance(3, [shift("E", [2, 2, 2])], [nurse(0, 3), nurse(1, 3)])
        path = Path(self._tmp.name) / "zero.json"
        path.write_text(json.dumps(zero))
        mh = Metaheuristic(60, str(path))
        mh.run()
        self.assertEqual(mh.report["best_penalty"], 0)
        self.assertEqual(mh.report["stop_reason"], "optimum_reached")
        self.assertEqual(mh.report["iterations"], 0)

    def test_infeasible_instance_is_an_explicit_failure(self):
        mh = Metaheuristic(60, self.path_infeasible)
        mh.run()
        self.assertEqual(mh.report["stop_reason"], "init_failed")
        self.assertFalse(mh.report["init_success"])
        self.assertIn("coverage impossible", mh.report["init_failure"])
        self.assertIsNone(mh.get_best_solution())  # no schedule is invented


class DeadlineTests(Files, unittest.TestCase):
    """Fake clock: tick = time added by EVERY clock() call.

    Clock calls in run(): #0 start, #1 end of reading, #2 hard check, then one HARD
    check per day in construction phase 1 (28 days -> calls #3..#30), one SOFT check
    per day in the filling phase (calls #31..), one call after construction, one soft
    check, and then one soft check per search iteration.  Call #k returns k * tick.
    """

    def test_deadline_before_construction(self):
        mh = Metaheuristic(0.05, self.path01, clock=FakeClock(0.1))
        mh.run()  # hard = 0.05, the read ends at 0.1 -> already expired
        self.assertEqual(mh.report["stop_reason"], "deadline_before_construction")
        self.assertIsNone(mh.get_best_solution())

    def test_deadline_during_phase_one_is_an_explicit_failure(self):
        # budget 1.0, tick 0.05: the check of day d reads (3 + d) * 0.05 and the hard
        # deadline is 1.0 -> fires at day 17 (floating point may move it by one day).
        mh = Metaheuristic(1.0, self.path01, clock=FakeClock(0.05))
        mh.run()
        r = mh.report
        self.assertEqual(r["stop_reason"], "init_timed_out")
        self.assertTrue(r["init_timed_out"])
        self.assertFalse(r["init_success"])
        day = int(re.search(r"before day (\d+)", r["init_failure"]).group(1))
        self.assertTrue(16 <= day <= 18, day)
        self.assertIsNone(mh.get_best_solution())  # never a partial schedule

    def test_deadline_during_filling_keeps_a_feasible_coverage_schedule(self):
        # budget 10, margin 5 -> soft 5.0, hard 10.0; tick 0.1.  Phase-1 checks end at
        # 3.0 (< hard).  The filling check of day k reads (31 + k) * 0.1 -> fires at k = 19.
        mh = Metaheuristic(10, self.path01, safety_margin=5.0, clock=FakeClock(0.1))
        mh.run()
        r = mh.report
        self.assertTrue(r["init_success"])
        self.assertTrue(r["fill_interrupted"])
        self.assertEqual(r["stop_reason"], "deadline")
        self.assertEqual(r["iterations"], 0)  # the soft deadline had passed: no search
        best = mh.get_best_solution()
        assert_feasible(self, best, self.instance["01"])
        full = Metaheuristic(10, self.path01, max_iterations=1)
        full.run()
        worked = lambda s: sum(c != OFF for row in s for c in row)
        self.assertGreater(worked(best), 140)                    # some filling happened
        self.assertLess(worked(best), worked(full.get_best_solution()))  # but not all of it

    def test_deadline_inside_the_loop_stops_it_and_keeps_the_best(self):
        # budget 10, margin auto = min(1, 0.5) = 0.5 -> soft 9.5.  About 61 ticks are used
        # before the loop (t = 3.05), then one tick per iteration -> about 129 iterations.
        clock = FakeClock(0.05)
        mh = Metaheuristic(10, self.path01, clock=clock)
        mh.run()
        r = mh.report
        self.assertEqual(r["stop_reason"], "deadline")
        self.assertTrue(100 <= r["iterations"] <= 160, r["iterations"])
        self.assertLessEqual(r["total_seconds"], 10.0)
        self.assertTrue(r["final_valid"])
        self.assertLessEqual(r["best_penalty"], r["initial_penalty"])
        assert_feasible(self, mh.get_best_solution(), self.instance["01"])

    def test_budget_is_capped_at_120_seconds(self):
        # tick 0.25 s: the two clock calls made after the soft deadline fires (search time and
        # total) cost 0.5 simulated seconds, which the 1 s margin covers.  With a tick as big as
        # the margin itself the simulated bookkeeping would eat the whole margin.
        mh = Metaheuristic(1000, self.path01, clock=FakeClock(0.25))
        mh.run()
        r = mh.report
        self.assertEqual(r["budget_seconds"], MAX_RUN_SECONDS)
        self.assertEqual(r["stop_reason"], "deadline")
        self.assertLessEqual(r["total_seconds"], MAX_RUN_SECONDS)
        self.assertGreater(r["iterations"], 0)

    def test_budget_smaller_than_the_margin_still_returns_a_feasible_schedule(self):
        mh = Metaheuristic(0.5, self.path01, safety_margin=1.0)  # real clock; soft is already past
        mh.run()
        r = mh.report
        self.assertTrue(r["init_success"] and r["fill_interrupted"])
        self.assertEqual(r["iterations"], 0)
        best = mh.get_best_solution()
        assert_feasible(self, best, self.instance["01"])
        self.assertEqual(sum(c != OFF for row in best for c in row), 28 * 5)  # coverage only
        self.assertLessEqual(r["total_seconds"], 0.5)


class RealTimeBoundTests(Files, unittest.TestCase):
    def test_whole_run_stays_inside_the_budget_and_returns_a_valid_best(self):
        started = time.monotonic()
        mh = Metaheuristic(2.0, self.path01)
        mh.run()
        best = mh.get_best_solution()
        wall = time.monotonic() - started
        self.assertLessEqual(wall, 2.0)
        self.assertLessEqual(mh.report["total_seconds"], 2.0)
        self.assertEqual(mh.report["stop_reason"], "deadline")
        self.assertTrue(mh.report["final_valid"])
        assert_feasible(self, best, self.instance["01"])
        self.assertLess(penalty(best, self.instance["01"]), mh.report["initial_penalty"])

    def test_best_can_be_read_while_run_is_executing_and_never_gets_worse(self):
        mh = Metaheuristic(2.0, self.path01)
        worker = threading.Thread(target=mh.run)
        worker.start()
        snapshots = []
        while worker.is_alive():
            best = mh.get_best_solution()
            if best:
                snapshots.append(best)
            time.sleep(0.02)
        worker.join()
        self.assertGreater(len(snapshots), 3)
        inst = self.instance["01"]
        values = []
        for snap in snapshots:
            self.assertTrue(validate_schedule(snap, inst).feasible)  # always a complete feasible one
            values.append(penalty(snap, inst))
        self.assertEqual(values, sorted(values, reverse=True))      # monotone non-increasing

    def test_an_exception_in_the_search_does_not_lose_the_best(self):
        mh = Metaheuristic(5, self.path01)
        with mock.patch.object(metaheuristic.LocalSearch, "run", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                mh.run()
        assert_feasible(self, mh.get_best_solution(), self.instance["01"])
        self.assertIsNotNone(mh.report["total_seconds"])  # timing recorded in the finally block
        self.assertTrue(mh.report["final_valid"])
        self.assertEqual(mh.termination_reason, "error: RuntimeError")

    def test_if_final_validation_rejected_the_best_the_initial_schedule_is_returned(self):
        mh = Metaheuristic(5, self.path01, max_iterations=200)
        with mock.patch.object(Metaheuristic, "_validate_schedule", return_value=False):
            mh.run()
        self.assertTrue(mh.report["fallback_to_initial"])
        self.assertEqual(mh.get_best_solution(), [list(r) for r in mh._initial])
        self.assertEqual(mh.best_solution, mh.get_best_solution())


class ReproducibilityTests(Files, unittest.TestCase):
    def _trace(self, path, **options):
        mh = Metaheuristic(120, path, **options)
        mh.run()
        return {"best": mh.get_best_solution(), "history": list(mh._search.history),
                "current": mh._search.current_schedule(),
                "decisions": dict(mh.report["decisions"]),
                "iterations": mh.report["iterations"], "initial": mh._initial}

    def test_same_seed_same_configuration_same_trajectory(self):
        a = self._trace(self.path01, seed=5, max_iterations=250)
        b = self._trace(self.path01, seed=5, max_iterations=250)
        self.assertEqual(a, b)
        self.assertEqual(a["iterations"], 250)

    def test_same_seed_with_non_default_parameters(self):
        options = dict(seed=11, max_iterations=200, swap_probability=0.3, tolerance=1.0,
                       repair=False, randomize_initial=True)
        self.assertEqual(self._trace(self.path01, **options), self._trace(self.path01, **options))

    def test_different_seeds_give_different_trajectories(self):
        a = self._trace(self.path01, seed=1, max_iterations=250)
        b = self._trace(self.path01, seed=2, max_iterations=250)
        self.assertNotEqual((a["current"], a["decisions"]), (b["current"], b["decisions"]))

    def test_global_random_state_is_irrelevant(self):
        random.seed(123)
        a = self._trace(self.path01, seed=4, max_iterations=150)
        random.seed(999)
        random.random()
        b = self._trace(self.path01, seed=4, max_iterations=150)
        self.assertEqual(a, b)

    def test_randomize_initial_uses_the_seed(self):
        init = lambda s: self._trace(self.path01, seed=s, max_iterations=1,
                                     randomize_initial=True)["initial"]
        self.assertEqual(init(1), init(1))
        self.assertNotEqual(init(1), init(2))
        deterministic = lambda s: self._trace(self.path01, seed=s, max_iterations=1)["initial"]
        self.assertEqual(deterministic(1), deterministic(2))

    def test_wall_clock_runs_are_prefixes_of_each_other(self):
        # With a time limit the number of iterations depends on machine speed, but the
        # trajectory is the same: the improvements recorded up to the iteration both
        # runs reached must coincide.
        runs = []
        for budget in (1.0, 2.0):
            mh = Metaheuristic(budget, self.path01, seed=7)
            mh.run()
            runs.append((mh.report["iterations"], mh._search.history))
        common = min(runs[0][0], runs[1][0])
        self.assertGreater(common, 50)
        cut = lambda history: [h for h in history if h[0] <= common]
        self.assertEqual(cut(runs[0][1]), cut(runs[1][1]))

    def test_same_result_in_separate_processes_with_different_hash_seeds(self):
        script = (
            "import sys, json, hashlib\n"
            "from metaheuristic import Metaheuristic\n"
            "mh = Metaheuristic(120, sys.argv[1], seed=3, max_iterations=200)\n"
            "mh.run()\n"
            "blob = json.dumps([mh.get_best_solution(), mh._search.history, mh.report['decisions']])\n"
            "print(hashlib.sha256(blob.encode()).hexdigest())\n")
        digests = set()
        for hash_seed in ("0", "1", "4242"):
            env = {**os.environ, "PYTHONHASHSEED": hash_seed, "PYTHONPATH": str(HERE)}
            out = subprocess.run([sys.executable, "-c", script, self.path01], cwd=HERE, env=env,
                                 capture_output=True, text=True, check=True)
            digests.add(out.stdout.strip())
        self.assertEqual(len(digests), 1, digests)


if __name__ == "__main__":
    unittest.main()
