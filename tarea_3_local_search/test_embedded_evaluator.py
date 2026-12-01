"""The evaluator embedded in ``metaheuristic.py`` (section 1) must be exactly the shared
``schedule_evaluator.py``: same text, same behaviour.

If you change ``schedule_evaluator.py`` (e.g. a rule or a bug fix), copy the new definitions
into section 1 of ``metaheuristic.py``; these tests fail until both agree again.
"""

import inspect
import random
import unittest

import metaheuristic as embedded
import schedule_evaluator as shared
from hand_cases import CASES
from test_initial_solution import public_instances


def summary(result):
    return (result.feasible, tuple(result.violations),
            getattr(result, "total_penalty", None), dict(getattr(result, "penalties", {})))


def outcome(function, schedule, instance):
    try:
        return ("ok", summary(function(schedule, instance)))
    except Exception as error:  # same exception type and message expected from both copies
        return ("error", type(error).__name__, str(error))


class SourceTests(unittest.TestCase):
    def test_every_definition_of_the_shared_evaluator_is_copied_verbatim(self):
        definitions = [(name, obj) for name, obj in vars(shared).items()
                       if getattr(obj, "__module__", None) == shared.__name__
                       and (inspect.isfunction(obj) or inspect.isclass(obj))]
        self.assertGreater(len(definitions), 10)
        for name, obj in definitions:
            with self.subTest(definition=name):
                copy = getattr(embedded, name, None)
                self.assertIsNotNone(copy, f"{name} is missing in metaheuristic.py")
                self.assertEqual(inspect.getsource(copy), inspect.getsource(obj))
        self.assertEqual(embedded.OFF, shared.OFF)


class BehaviourTests(unittest.TestCase):
    def _compare(self, schedule, instance):
        for name in ("validate_schedule", "evaluate_schedule"):
            self.assertEqual(outcome(getattr(embedded, name), schedule, instance),
                             outcome(getattr(shared, name), schedule, instance), name)

    def test_same_results_on_the_hand_calculated_cases(self):
        for case in CASES:
            with self.subTest(case=case.case_id):
                self._compare(case.schedule, case.instance)

    def test_same_results_on_malformed_input(self):
        case = CASES[0]
        self._compare(case.schedule[:-1], case.instance)                       # wrong rows
        self._compare([row[:-1] for row in case.schedule], case.instance)      # wrong columns
        self._compare([["X"] * len(case.schedule[0]) for _ in case.schedule], case.instance)

    def test_same_results_on_random_valid_and_corrupted_schedules(self):
        rng = random.Random(2026)
        for name, instance in public_instances().items():
            start = embedded.construct_initial_schedule(instance).schedule
            shifts = [s["shift_id"] for s in instance["shifts"]] + ["OFF"]
            for k in range(25):
                schedule = [list(row) for row in start]
                for _ in range(rng.choice([0, 1, 5, 40, 300])):  # 0 = untouched (feasible)
                    n = rng.randrange(len(schedule))
                    schedule[n][rng.randrange(len(schedule[n]))] = rng.choice(shifts)
                with self.subTest(instance=name, k=k):
                    self._compare(schedule, instance)


if __name__ == "__main__":
    unittest.main()
