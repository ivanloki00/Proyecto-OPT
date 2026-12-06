"""Issue #19: independent black-box QA for the refactored Local Search.

No imports from obsolete test_initial_solution/test_metaheuristic internals.
Run from the repository root (Windows PowerShell):
    python -m unittest tarea_3_local_search/test_issue19_local_search_qa.py -v

Optional seven-instance acceptance run (about 70 seconds):
    $env:NRP_QA_FULL="1"
    python -m unittest tarea_3_local_search/test_issue19_local_search_qa.py -v
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
META_FILE = ROOT / "tarea_3_local_search" / "metaheuristic.py"
INSTANCE_DIR = ROOT / "instances"
import sys
sys.path.insert(0, str(ROOT / "files"))
from schedule_evaluator import evaluate_schedule

spec = importlib.util.spec_from_file_location("issue19_local_search", META_FILE)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot import {META_FILE}")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Metaheuristic = module.Metaheuristic


class LocalSearchIssue19QA(unittest.TestCase):
    def test_tournament_method_signatures(self):
        for method, expected in (
            (Metaheuristic.read_problem_instance, ["self", "problem_path"]),
            (Metaheuristic.run, ["self"]),
            (Metaheuristic.get_best_solution, ["self"]),
        ):
            self.assertEqual(list(inspect.signature(method).parameters), expected)
        params = list(inspect.signature(Metaheuristic.__init__).parameters.values())
        self.assertEqual([x.name for x in params[:3]],
                         ["self", "time_deadline", "problem_path"])
        self.assertTrue(all(x.default is inspect.Parameter.empty for x in params[:3]))
        self.assertTrue(all(x.default is not inspect.Parameter.empty
                            for x in params[3:]
                            if x.kind is not inspect.Parameter.VAR_KEYWORD))

    def test_no_solution_before_run_and_copy_protection(self):
        model = Metaheuristic(2, str(INSTANCE_DIR / "01.json"))
        self.assertIsNone(model.get_best_solution())
        model.best_solution = [["OFF", "E"]]
        solution = model.get_best_solution()
        solution[0][0] = "E"
        self.assertEqual(model.get_best_solution(), [["OFF", "E"]])

    def test_bad_json_rejected_instead_of_fake_solution(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "bad.json"
            p.write_text("{bad", encoding="utf-8")
            model = Metaheuristic(2, str(p))
            with self.assertRaises(json.JSONDecodeError):
                model.run()
            self.assertIsNone(model.get_best_solution())

    def _check_instance(self, number: int, budget: float):
        path = INSTANCE_DIR / f"{number:02d}.json"
        self.assertTrue(path.is_file(), f"Missing {path}")
        with path.open(encoding="utf-8") as file:
            instance = json.load(file)

        start = time.perf_counter()
        model = Metaheuristic(budget, str(path), seed=2026)
        model.run()
        schedule = model.get_best_solution()
        elapsed = time.perf_counter() - start

        # A small scheduling allowance avoids false failures on loaded Windows hosts.
        self.assertLessEqual(elapsed, budget + 0.35,
                             f"{path.name}: exceeded budget ({elapsed:.3f}s)")
        self.assertIsNotNone(schedule, f"{path.name}: no schedule; {model.termination_reason}")
        self.assertIsInstance(schedule, list)
        self.assertEqual(len(schedule), len(instance["nurses"]))
        self.assertTrue(all(isinstance(row, list) and
                            len(row) == instance["number_of_days"] for row in schedule))
        self.assertTrue(all(isinstance(v, str) for row in schedule for v in row))

        result = evaluate_schedule(schedule, instance)
        self.assertTrue(result.feasible,
                        f"{path.name}: hard violations: {result.violations}")
        self.assertEqual(len(result.penalties), 9)
        self.assertAlmostEqual(result.total_penalty, sum(result.penalties.values()))

        internal_total, internal_breakdown = model._evaluate_schedule(schedule)
        self.assertAlmostEqual(internal_total, result.total_penalty,
                               msg=f"{path.name}: internal/external objective mismatch")
        self.assertEqual(dict(internal_breakdown), dict(result.penalties),
                         f"{path.name}: penalty breakdown differs")

        print(f"\\n{path.name}: feasible=True penalty={result.total_penalty} "
              f"elapsed={elapsed:.3f}s reason={model.termination_reason}", flush=True)

    def test_current_version_smoke_instance_01(self):
        self._check_instance(1, budget=3)

    @unittest.skipUnless(os.environ.get("NRP_QA_FULL") == "1",
                         "Set NRP_QA_FULL=1 to validate all seven instances")
    def test_all_seven_public_instances(self):
        for n in range(1, 8):
            with self.subTest(instance=f"{n:02d}"):
                self._check_instance(n, budget=10)


if __name__ == "__main__":
    unittest.main()
