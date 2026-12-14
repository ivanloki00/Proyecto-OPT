"""Fix feasible rosters and compare the actual MILP objective with the evaluator."""
import json
import random
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from milp import MILP
from ortools.linear_solver import pywraplp
from schedule_evaluator import evaluate_schedule
from metaheuristicas.vns_tabu.metaheuristic import Metaheuristic


class MILPRegressionQA(unittest.TestCase):
    def test_fixed_roster_objective(self):
        for path in sorted((ROOT / "instances").glob("[0-9][0-9].json")):
            with self.subTest(instance=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                vns = Metaheuristic(10, str(path), seed=2026)
                vns.read_problem_instance(str(path))
                vns._prepare()
                vns._load(vns._construct())
                rng = random.Random(2026)
                for _ in range(100):
                    changes = rng.choice(vns._gens)(rng)
                    ev = vns._evaluate(changes) if changes else None
                    if ev is not None:
                        vns._apply(ev)
                names = ["OFF"] + [s["shift_id"] for s in data["shifts"]]
                roster = [[names[x] for x in row] for row in vns._sched]
                expected = evaluate_schedule(roster, data)
                self.assertTrue(expected.feasible)
                model = MILP(120, str(path), solver_type="SCIP")
                model.read_problem_instance(str(path))
                solver = model._build_model(time.monotonic() + 60)
                self.assertIsNotNone(solver)
                for (n, d, shift), var in model.variables.items():
                    value = int(roster[n][d] == shift)
                    var.SetBounds(value, value)
                solver.SetTimeLimit(30000)
                self.assertEqual(solver.Solve(), pywraplp.Solver.OPTIMAL)
                self.assertAlmostEqual(solver.Objective().Value(), expected.total_penalty, places=5)


if __name__ == "__main__":
    unittest.main()

