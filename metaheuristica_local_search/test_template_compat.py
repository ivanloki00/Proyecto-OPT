"""Compatibility with the course template (``metaheuristic.py``) and ``tester.py``.

The template says: the headers of the mandatory methods cannot change; ``__init__`` may
add optional parameters with defaults; ``run`` must keep the call to
``read_problem_instance(self.problem_path)``; ``self.best_solution`` holds the best
solution so far.  ``tester.py`` runs ``met.run`` under ``func_timeout(deadline, ...)``.
"""

import ast
import inspect
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import warnings
from pathlib import Path
from unittest import mock

import metaheuristic
from metaheuristic import Metaheuristic
from schedule_evaluator import evaluate_schedule
from test_initial_solution import assert_feasible, public_instances
from test_metaheuristic import Files

try:
    from func_timeout import FunctionTimedOut, func_timeout
except ImportError:  # pragma: no cover
    func_timeout = None

HERE = Path(__file__).parent


class TemplateSignatureTests(unittest.TestCase):
    def test_mandatory_method_headers_are_those_of_the_template(self):
        names = lambda f: list(inspect.signature(f).parameters)
        self.assertEqual(names(Metaheuristic.read_problem_instance), ["self", "problem_path"])
        self.assertEqual(names(Metaheuristic.get_best_solution), ["self"])
        self.assertEqual(names(Metaheuristic.run), ["self"])

    def test_init_starts_with_the_template_arguments_and_only_adds_optional_ones(self):
        params = list(inspect.signature(Metaheuristic.__init__).parameters.values())
        self.assertEqual([p.name for p in params[:3]], ["self", "time_deadline", "problem_path"])
        self.assertTrue(params[1].default is params[1].empty and params[2].default is params[2].empty)
        extras = [p for p in params[3:] if p.kind is not inspect.Parameter.VAR_KEYWORD]
        self.assertTrue(all(p.default is not p.empty for p in extras))
        self.assertIs(params[-1].kind, inspect.Parameter.VAR_KEYWORD)  # **kwargs kept

    def test_template_attributes_exist_after_init(self):
        mh = Metaheuristic(20, "instance1.txt")
        self.assertEqual(mh.problem_path, "instance1.txt")
        self.assertEqual(mh.time_deadline, 20)
        self.assertIsNone(mh.best_solution)
        self.assertIsNone(mh.get_best_solution())


class SingleFileTests(Files, unittest.TestCase):
    """metaheuristic.py must not call code of other files of the project."""

    STDLIB_ONLY = {"__future__", "collections", "dataclasses", "enum", "inspect", "json",
                   "pathlib", "random", "sys", "time", "typing", "warnings"}

    def test_metaheuristic_py_imports_only_the_standard_library(self):
        tree = ast.parse((HERE / "metaheuristic.py").read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative imports are not allowed")
                imported.add(node.module.split(".")[0])
        self.assertLessEqual(imported, self.STDLIB_ONLY, imported - self.STDLIB_ONLY)
        for project_file in ("initial_solution", "local_search", "schedule_evaluator", "milp"):
            self.assertNotIn(project_file, imported)

    def test_it_runs_end_to_end_alone_in_an_empty_folder(self):
        script = (
            "import json\n"
            "from metaheuristic import Metaheuristic\n"
            "mh = Metaheuristic(3, 'inst.json', max_iterations=100)\n"
            "mh.run()\n"
            "best = mh.best_solution\n"
            "print(json.dumps([mh.termination_reason, mh._validate_schedule(best),\n"
            "                  mh._evaluate_schedule(best)[0], mh.report['initial_penalty']]))\n")
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "metaheuristic.py").write_text(
                (HERE / "metaheuristic.py").read_text(encoding="utf-8"), encoding="utf-8")
            (Path(folder) / "inst.json").write_text(
                Path(self.path01).read_text(encoding="utf-8"), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            out = subprocess.run([sys.executable, "-c", script], cwd=folder, env=env,
                                 capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        reason, valid, cost, initial = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertEqual((reason, valid), ("max_iterations", True))
        self.assertLess(cost, initial)


class KwargsTests(unittest.TestCase):
    def test_template_example_call_does_not_crash_but_warns(self):
        # Template docstring: Metaheuristic(20, 'instance1.txt', mut_prob=0.3)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            mh = Metaheuristic(20, "instance1.txt", mut_prob=0.3)
        self.assertEqual(mh.ignored_options, {"mut_prob": 0.3})
        self.assertTrue(any("mut_prob" in str(w.message) for w in caught))

    def test_known_options_work_by_keyword_and_position(self):
        mh = Metaheuristic(20, "x.json", 7, 0.25, tolerance=1.0)
        self.assertEqual((mh.seed, mh.swap_probability, mh.tolerance), (7, 0.25, 1.0))
        self.assertEqual(mh.ignored_options, {})


class TemplateBehaviourTests(Files, unittest.TestCase):
    def test_run_keeps_the_mandatory_read_call(self):
        mh = Metaheuristic(3, self.path01, max_iterations=5)
        with mock.patch.object(Metaheuristic, "read_problem_instance", autospec=True,
                               side_effect=Metaheuristic.read_problem_instance) as spy:
            mh.run()
        spy.assert_called_once_with(mh, self.path01)

    def test_best_solution_attribute_and_getter_agree_and_have_the_external_format(self):
        inst = self.instance["01"]
        mh = Metaheuristic(2.0, self.path01)
        mh.run()
        best = mh.get_best_solution()
        self.assertEqual(mh.best_solution, best)
        self.assertIsInstance(best, list)
        self.assertEqual(len(best), len(inst["nurses"]))  # one row per nurse
        shift_ids = {s["shift_id"] for s in inst["shifts"]}
        for row in best:
            self.assertIsInstance(row, list)
            self.assertEqual(len(row), inst["number_of_days"])  # one cell per day
            self.assertTrue(all(isinstance(c, str) and (c == "OFF" or c in shift_ids) for c in row))
        assert_feasible(self, best, inst)
        # improvements found DURING the search must reach both the attribute and the getter
        self.assertLess(evaluate_schedule(best, inst).total_penalty, mh.report["initial_penalty"])

    def test_getter_returns_independent_copies(self):
        mh = Metaheuristic(2.0, self.path01, max_iterations=30)
        mh.run()
        first = mh.get_best_solution()
        first[0][0] = "ZZZ"
        self.assertNotEqual(mh.get_best_solution()[0][0], "ZZZ")
        mh.best_solution[1][1] = "ZZZ"  # even a careless write to the template attribute...
        self.assertNotEqual(mh.get_best_solution()[1][1], "ZZZ")  # ...does not reach the real best


@unittest.skipIf(func_timeout is None, "func_timeout is not installed")
class FuncTimeoutHarnessTests(Files, unittest.TestCase):
    """Replicates tester.py: func_timeout(deadline, met.run), deadline == time_deadline."""

    def test_normal_run_finishes_before_the_harness_deadline(self):
        mh = Metaheuristic(3, self.path01)
        started = time.time()
        func_timeout(3, mh.run)  # must NOT raise FunctionTimedOut
        self.assertLess(time.time() - started, 3.0)
        assert_feasible(self, mh.get_best_solution(), self.instance["01"])

    def test_forced_timeout_leaves_a_complete_feasible_best(self):
        # The algorithm believes it has 60 s, the harness cuts at 1.5 s: func_timeout
        # injects an exception in the middle of the search.
        inst = self.instance["01"]
        mh = Metaheuristic(60, self.path01)
        started = time.time()
        with self.assertRaises(FunctionTimedOut):
            func_timeout(1.5, mh.run)
        self.assertLess(time.time() - started, 5.0)
        time.sleep(0.3)  # let the killed thread run its `finally`
        self.assertEqual(mh.termination_reason, "interrupted")
        best = mh.get_best_solution()
        self.assertTrue(best)
        assert_feasible(self, best, inst)
        assert_feasible(self, mh.best_solution, inst)
        initial = Metaheuristic(60, self.path01, max_iterations=1)
        initial.run()
        self.assertLessEqual(evaluate_schedule(best, inst).total_penalty,
                             evaluate_schedule(initial.get_best_solution(), inst).total_penalty)

    def test_timeout_during_construction_never_leaves_a_partial_schedule(self):
        # Cut very early (inside read/construction at best): the answer is either
        # nothing ([]) or a complete feasible schedule, never something in between.
        inst = self.instance["01"]
        for cut in (0.001, 0.003, 0.006, 0.01):
            with self.subTest(cut=cut):
                mh = Metaheuristic(60, self.path01)
                try:
                    func_timeout(cut, mh.run)
                except FunctionTimedOut:
                    pass
                time.sleep(0.2)
                best = mh.get_best_solution()
                if best:
                    assert_feasible(self, best, inst)


@unittest.skipUnless((HERE / "tester.py").exists() and func_timeout is not None,
                     "tester.py / func_timeout not available")
class RealTesterScriptTests(Files, unittest.TestCase):
    def test_tester_py_runs_our_class_without_errors_inside_the_deadline(self):
        env = {**os.environ, "PYTHONPATH": str(HERE)}
        started = time.time()
        out = subprocess.run([sys.executable, "tester.py", "-d", "4", "-i", self.path01],
                             cwd=HERE, env=env, capture_output=True, text=True, timeout=30)
        elapsed = time.time() - started
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stderr.strip(), "")
        self.assertLess(elapsed, 4.0 + 1.5)  # 4 s of budget + interpreter start / imports


class Tester1HelpersTests(Files, unittest.TestCase):
    """What tester_1.py calls on the object: termination_reason, _validate_schedule, _evaluate_schedule."""

    def test_validate_schedule_helper(self):
        mh = Metaheuristic(3, self.path01, max_iterations=20)
        mh.run()
        best = mh.best_solution
        self.assertTrue(mh._validate_schedule(best))
        broken = [list(r) for r in best]
        broken[0][0] = "NOT_A_SHIFT"
        self.assertFalse(mh._validate_schedule(broken))                  # unknown shift id
        self.assertFalse(mh._validate_schedule(best[:-1]))               # wrong dimensions
        self.assertFalse(mh._validate_schedule([["OFF"] * 28 for _ in best]))  # coverage missing
        self.assertFalse(mh._validate_schedule(None))

    def test_evaluate_schedule_helper_returns_cost_and_breakdown(self):
        inst = self.instance["01"]
        mh = Metaheuristic(3, self.path01, max_iterations=20)
        mh.run()
        cost, penalties = mh._evaluate_schedule(mh.best_solution)
        reference = evaluate_schedule(mh.best_solution, inst)
        self.assertEqual((cost, penalties), (reference.total_penalty, dict(reference.penalties)))
        self.assertEqual(len(penalties), 9)
        self.assertEqual(cost, sum(penalties.values()))
        cost, _ = mh._evaluate_schedule([["OFF"] * 28 for _ in mh.best_solution])
        self.assertEqual(cost, float("inf"))  # infeasible schedules are never given a finite cost
        self.assertEqual(mh._evaluate_schedule(None), (float("inf"), {}))

    def test_reason_is_interrupted_even_if_the_cut_lands_inside_the_final_step(self):
        # tester_1.py prints met.termination_reason after a FunctionTimedOut; it must never be
        # None, not even when the injected exception hits while `_finish` is still running.
        mh = Metaheuristic(60, self.path01, max_iterations=5)
        with mock.patch.object(Metaheuristic, "_finish", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                mh.run()
        self.assertEqual(mh.termination_reason, "interrupted")

    def test_termination_reason_values(self):
        mh = Metaheuristic(60, self.path01, max_iterations=10)
        self.assertIsNone(mh.termination_reason)
        mh.run()
        self.assertEqual(mh.termination_reason, "max_iterations")
        mh = Metaheuristic(1.0, self.path01)
        mh.run()
        self.assertEqual(mh.termination_reason, "deadline")
        mh = Metaheuristic(60, self.path_infeasible)
        mh.run()
        self.assertEqual(mh.termination_reason, "init_failed")
        self.assertIsNone(mh.get_best_solution())  # tester_1.py treats None as "no solution"


@unittest.skipUnless((HERE / "tester_1.py").exists() and func_timeout is not None,
                     "tester_1.py / func_timeout not available")
class RealTester1ScriptTests(Files, unittest.TestCase):
    def _run(self, path, deadline):
        env = {**os.environ, "PYTHONPATH": str(HERE), "PYTHONIOENCODING": "utf-8"}
        return subprocess.run([sys.executable, "tester_1.py", "-d", str(deadline), "-i", path],
                              cwd=HERE, env=env, capture_output=True, text=True,
                              encoding="utf-8", timeout=60)

    def test_prints_a_consistent_report_of_the_solution(self):
        out = self._run(self.path01, 4)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stderr.strip(), "")
        fields = dict(line.split(":", 1) for line in out.stdout.splitlines() if ":" in line)
        fields = {k.strip(): v.strip() for k, v in fields.items()}
        n_nurses = len(self.instance["01"]["nurses"])
        self.assertEqual(fields["Factible"], "True")
        self.assertEqual(fields["Motivo parada"], "deadline")
        self.assertEqual(fields["Dimensiones"], f"{n_nurses} enfermeros x 28 días")
        self.assertLess(float(fields["Tiempo total"].split()[0]), 4.0)
        breakdown = ast.literal_eval(fields["Desglose"])
        self.assertEqual(len(breakdown), 9)
        self.assertEqual(float(fields["Penalización"]), sum(breakdown.values()))
        self.assertLess(float(fields["Penalización"]), 419.0)  # better than the start (inst. 01)

    def test_prints_the_failure_line_for_an_infeasible_instance(self):
        out = self._run(self.path_infeasible, 3)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stdout.startswith("[FALLO] No se obtuvo solución factible"), out.stdout)
        self.assertIn("motivo: init_failed", out.stdout)


if __name__ == "__main__":
    unittest.main()
