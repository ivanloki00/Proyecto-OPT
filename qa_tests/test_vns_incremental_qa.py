"""Deterministic differential QA against the common evaluator."""
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from schedule_evaluator import evaluate_schedule
from metaheuristicas.vns_tabu.metaheuristic import Metaheuristic


class IncrementalQA(unittest.TestCase):
    def test_all_instances_and_neighborhoods(self):
        for path in sorted((ROOT / "instances").glob("[0-9][0-9].json")):
            with self.subTest(instance=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                model = Metaheuristic(10, str(path), seed=2026)
                model.read_problem_instance(str(path))
                model._prepare()
                initial = model._construct()
                self.assertIsNotNone(initial)
                model._load(initial)
                names = ["OFF"] + [s["shift_id"] for s in data["shifts"]]
                def score(codes):
                    return evaluate_schedule([[names[x] for x in row] for row in codes], data)
                self.assertTrue(score(initial).feasible)
                self.assertEqual(model._total, score(initial).total_penalty)
                rng = random.Random(2026)
                for gen in model._gens:
                    accepted = 0
                    for _ in range(500):
                        changes = gen(rng)
                        if not changes:
                            continue
                        before = [r[:] for r in model._sched]
                        old = model._total
                        candidate = [r[:] for r in before]
                        for n, d, v in changes:
                            candidate[n][d] = v
                        expected = score(candidate)
                        ev = model._evaluate(changes)
                        self.assertEqual(before, model._sched)
                        self.assertEqual(old, model._total)
                        self.assertEqual(ev is not None, expected.feasible)
                        if ev is None:
                            continue
                        self.assertEqual(old + ev[0], expected.total_penalty)
                        model._apply(ev)
                        self.assertEqual(model._sched, candidate)
                        self.assertEqual(model._total, expected.total_penalty)
                        accepted += 1
                        if accepted == 20:
                            break
                    self.assertGreater(accepted, 0, gen.__name__)


if __name__ == "__main__":
    unittest.main()

