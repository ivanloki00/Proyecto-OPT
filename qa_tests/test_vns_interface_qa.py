"""Public interface and feasibility checks; not a benchmark."""
import inspect
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from schedule_evaluator import evaluate_schedule
from metaheuristicas.vns_tabu.metaheuristic import Metaheuristic


class VNSInterfaceQA(unittest.TestCase):
    def test_interface(self):
        path = ROOT / "instances/01.json"
        model = Metaheuristic(2, str(path), seed=2026)
        self.assertIn("time_deadline", inspect.signature(Metaheuristic).parameters)
        self.assertIn("problem_path", inspect.signature(Metaheuristic).parameters)
        self.assertTrue(callable(model.read_problem_instance))
        self.assertFalse(model.get_best_solution())

    def test_feasible_and_defensive_copy(self):
        paths = sorted((ROOT / "instances").glob("[0-9][0-9].json"))
        self.assertEqual(len(paths), 7)
        budget = 10 if os.getenv("NRP_QA_FULL") == "1" else 2
        for path in paths:
            with self.subTest(instance=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                start = time.monotonic()
                model = Metaheuristic(budget, str(path), seed=2026)
                model.run()
                roster = model.get_best_solution()
                elapsed = time.monotonic() - start
                self.assertTrue(roster)
                result = evaluate_schedule(roster, data)
                self.assertTrue(result.feasible, result.violations)
                self.assertEqual(result.total_penalty, model._best_cost)
                roster[0][0] = "INVALID"
                self.assertNotEqual(roster, model.get_best_solution())
                print(f"{path.name}: objective={result.total_penalty}, elapsed={elapsed:.3f}s")
                self.assertLessEqual(elapsed, budget, "Direct call exceeded budget; runner overhead tested separately")

    def test_impossible_coverage(self):
        data = json.loads((ROOT / "instances/01.json").read_text(encoding="utf-8"))
        for nurse in data["nurses"]:
            nurse["skills"] = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "impossible.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            model = Metaheuristic(2, str(path), seed=2026)
            model.run()
            self.assertFalse(model.get_best_solution())


if __name__ == "__main__":
    unittest.main()

