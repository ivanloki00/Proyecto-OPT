"""Tests for the local search in ``metaheuristic.py`` (section 3): operators, repair, acceptance and best preservation.

Controlled instances (all numbers hand-calculated in the comments):

T1  D=3, one shift E (demand 2/2/2).  n0 free; n1 wants exactly 3 assignments in
    one run of 3 days.  Used for the effect of a Reassign on the breakdown.
T2  D=3, shifts E and L (demand 1 each), n0 dislikes the pattern E-L, n2 idle.
    Used for a Swap and for the acceptance table.
T3  D=2, shifts E (Nurse) and H (HeadNurse); only n0 is a head nurse.
    Used for rejected, repairable and non-repairable moves.
T4  D=2, shifts E and L, two nurses: the only possible replacement is busy.
"""

import copy
import random
import unittest
from collections import Counter
from unittest import mock

import metaheuristic
from hand_cases import CASES, instance, nurse, shift
from metaheuristic import construct_initial_schedule
from metaheuristic import (Decision, LocalSearch, MoveStatus, Problem, Reassign, SwapNurses,
                          apply_move, hard_violations_local, sample_move)
from schedule_evaluator import OFF, EvaluationResult, evaluate_schedule, validate_schedule
from test_initial_solution import assert_feasible, public_instances

T1 = instance(3, [shift("E", [2, 2, 2])],
              [nurse(0, 3),
               nurse(1, 3, min_assignments=3, max_assignments=3,
                     min_consecutive_days=3, max_consecutive_days=3)])
T1_S0 = [["E", "E", "E"], ["E", OFF, "E"]]

T2 = instance(3, [shift("E", [1, 1, 1]), shift("L", [1, 1, 1])],
              [nurse(0, 3, unwanted_patterns=["E-L"]), nurse(1, 3), nurse(2, 3)])
T2_S0 = [["E", "L", "E"], ["L", "E", "L"], [OFF, OFF, OFF]]

T3 = instance(2, [shift("E", [1, 1]), shift("H", [1, 1], "HeadNurse")],
              [nurse(0, 2, skills=["Nurse", "HeadNurse"]), nurse(1, 2), nurse(2, 2)],
              skills=("Nurse", "HeadNurse"))
T3_S0 = [["H", "H"], ["E", "E"], [OFF, OFF]]

T4 = instance(2, [shift("E", [1, 1]), shift("L", [1, 1])], [nurse(0, 2), nurse(1, 2)])
T4_S0 = [["E", "E"], ["L", "L"]]


def nonzero(schedule, inst):
    result = evaluate_schedule(schedule, inst)
    return result.feasible, {k: v for k, v in result.penalties.items() if v}


class MoveEffectOnBreakdownTests(unittest.TestCase):
    def test_reassign_improves_three_components(self):
        # Before, n1 = E - E.  E counts [2,1,2] vs [2,2,2] -> demand 1.
        # n1 works 2 days, wants [3,3] -> assignments 1.  n1 runs: [d0]=1, [d2]=1,
        # limits [3,3] -> 2 + 2 = 4 working_streaks.  Total 6.
        self.assertEqual(nonzero(T1_S0, T1),
                         (True, {"demand": 1, "assignments": 1, "working_streaks": 4}))
        result = apply_move(T1_S0, Reassign(1, 1, "E"), Problem(T1))
        self.assertIs(result.status, MoveStatus.VALID)
        # After, n1 = E E E: counts [2,2,2], 3 days in [3,3], one run of 3 -> total 0.
        self.assertEqual(nonzero(result.schedule, T1), (True, {}))

    def test_reassign_that_worsens_three_components(self):
        # From E E E / E E E take n1 off on day 0: n1 = - E E.
        # E counts [1,2,2] vs [2,2,2] -> demand 1; 2 days vs min 3 -> assignments 1;
        # one run of 2 vs min 3 -> working_streaks 1.  Total 3.
        full = [["E"] * 3, ["E"] * 3]
        result = apply_move(full, Reassign(1, 0, OFF), Problem(T1))
        self.assertIs(result.status, MoveStatus.VALID)
        self.assertEqual(nonzero(result.schedule, T1),
                         (True, {"demand": 1, "assignments": 1, "working_streaks": 1}))

    def test_swap_removes_an_unwanted_pattern_and_keeps_demand(self):
        # n0 = E L E has the pattern E-L once (window days 0-1) -> total 1.
        self.assertEqual(nonzero(T2_S0, T2), (True, {"unwanted_patterns": 1}))
        result = apply_move(T2_S0, SwapNurses(1, 0, 1), Problem(T2))
        self.assertIs(result.status, MoveStatus.VALID)
        # n0 = E E E (no E-L), n1 = L L L; counts per shift/day unchanged -> total 0.
        self.assertEqual(result.schedule, [["E"] * 3, ["L"] * 3, [OFF] * 3])
        self.assertEqual(nonzero(result.schedule, T2), (True, {}))


class RejectedMoveTests(unittest.TestCase):
    def test_preconditions_reject_with_the_expected_status(self):
        P = Problem(T3)
        cases = [
            (Reassign(1, 0, "H"), MoveStatus.REJECTED_SKILL),        # n1 is not HeadNurse
            (Reassign(1, 0, "X"), MoveStatus.REJECTED_UNKNOWN_SHIFT),
            (Reassign(1, 0, "E"), MoveStatus.REJECTED_NOOP),
            (Reassign(7, 0, "E"), MoveStatus.REJECTED_INDEX),
            (Reassign(1, 5, "E"), MoveStatus.REJECTED_INDEX),
            (SwapNurses(0, 0, 1), MoveStatus.REJECTED_SKILL),        # n1 would receive H
            (SwapNurses(0, 1, 1), MoveStatus.REJECTED_NOOP),
            (SwapNurses(0, 1, 9), MoveStatus.REJECTED_INDEX),
            (SwapNurses(0, 2, 2), MoveStatus.REJECTED_NOOP),
        ]
        for move, status in cases:
            with self.subTest(move=move):
                before = copy.deepcopy(T3_S0)
                result = apply_move(T3_S0, move, P)
                self.assertIs(result.status, status)
                self.assertIsNone(result.schedule)
                self.assertFalse(result.usable)
                self.assertEqual(T3_S0, before)

    def test_skill_is_rejected_by_the_precondition_not_by_the_fallback_check(self):
        # The post-move local check would also catch an unqualified cell, but the
        # precondition must reject first (no candidate is even built).
        P = Problem(T3)
        for move in (Reassign(1, 0, "H"), SwapNurses(0, 0, 1)):
            with self.subTest(move=move):
                result = apply_move(T3_S0, move, P)
                self.assertIs(result.status, MoveStatus.REJECTED_SKILL)
                self.assertIn("is not qualified for shift", result.reason)
                self.assertNotIn("lacks", result.reason)

    def test_swap_with_an_off_cell_is_valid(self):
        result = apply_move(T3_S0, SwapNurses(0, 1, 2), Problem(T3))
        self.assertIs(result.status, MoveStatus.VALID)
        self.assertEqual(result.schedule, [["H", "H"], [OFF, "E"], ["E", OFF]])
        assert_feasible(self, result.schedule, T3)

    def test_swaps_never_change_the_staffing_of_any_slot(self):
        P = Problem(T2)
        rng = random.Random(5)
        for _ in range(100):
            move = SwapNurses(rng.randrange(3), *rng.sample(range(3), 2))
            result = apply_move(T2_S0, move, P)
            if result.usable:
                for day in range(3):
                    for sid in ("E", "L"):
                        self.assertEqual(sum(r[day] == sid for r in result.schedule),
                                         sum(r[day] == sid for r in T2_S0))


class RepairTests(unittest.TestCase):
    def test_coverage_loss_is_repaired_with_a_free_qualified_nurse(self):
        # n1 leaves E on day 0: E would be uncovered.  Free qualified nurses on
        # day 0: n2 (OFF, Nurse).  n0 works H, so it is not a candidate.
        result = apply_move(T3_S0, Reassign(1, 0, OFF), Problem(T3))
        self.assertIs(result.status, MoveStatus.REPAIRED)
        self.assertEqual(result.repair, (Reassign(2, 0, "E"),))
        self.assertEqual(result.schedule, [["H", "H"], [OFF, "E"], ["E", OFF]])
        assert_feasible(self, result.schedule, T3)
        self.assertGreater(result.repair_seconds, 0.0)

    def test_repair_can_be_disabled_and_then_the_move_is_rejected(self):
        result = apply_move(T3_S0, Reassign(1, 0, OFF), Problem(T3), repair=False)
        self.assertIs(result.status, MoveStatus.REJECTED_COVERAGE)
        self.assertIsNone(result.schedule)
        self.assertIn("no qualified nurse on day 0", result.reason)

    def test_non_repairable_when_nobody_else_holds_the_skill(self):
        result = apply_move(T3_S0, Reassign(0, 0, OFF), Problem(T3))
        self.assertIs(result.status, MoveStatus.REJECTED_NON_REPAIRABLE)
        self.assertIsNone(result.schedule)
        self.assertIn("shift 'H' has no qualified nurse on day 0", result.reason)

    def test_non_repairable_when_the_only_replacement_is_busy(self):
        result = apply_move(T4_S0, Reassign(0, 0, OFF), Problem(T4))
        self.assertIs(result.status, MoveStatus.REJECTED_NON_REPAIRABLE)
        self.assertIsNone(result.schedule)

    def test_moving_to_another_shift_also_triggers_the_repair(self):
        # n0 E -> L on day 0 uncovers E; n1 is the only L worker but is busy, n2 is free.
        inst = instance(2, [shift("E", [1, 1]), shift("L", [1, 1])],
                        [nurse(0, 2), nurse(1, 2), nurse(2, 2)])
        sched = [["E", "E"], ["L", "L"], [OFF, OFF]]
        result = apply_move(sched, Reassign(0, 0, "L"), Problem(inst))
        self.assertIs(result.status, MoveStatus.REPAIRED)
        self.assertEqual(result.schedule, [["L", "E"], ["L", "L"], ["E", OFF]])
        assert_feasible(self, result.schedule, inst)

    def test_replacement_rule_prefers_no_request_then_lower_load(self):
        def build(requests):
            return instance(2, [shift("E", [1, 1])], [
                nurse(0, 2), nurse(1, 2, days_off_requests=requests), nurse(2, 2), nurse(3, 2)])
        sched = [["E", "E"], [OFF, OFF], [OFF, "E"], [OFF, OFF]]
        # n1 asked for day 0 off -> skipped; n2 already works a day (load 1/2) -> n3 (load 0).
        result = apply_move(sched, Reassign(0, 0, OFF), Problem(build([0])))
        self.assertEqual(result.repair, (Reassign(3, 0, "E"),))
        # Without the request n1 and n3 tie on load 0 -> lowest id (n1).
        result = apply_move(sched, Reassign(0, 0, OFF), Problem(build([])))
        self.assertEqual(result.repair, (Reassign(1, 0, "E"),))

    def test_repair_revalidates_the_whole_schedule_and_valid_moves_do_not(self):
        with mock.patch.object(metaheuristic, "validate_schedule",
                               wraps=validate_schedule) as spy:
            valid = apply_move(T3_S0, SwapNurses(0, 1, 2), Problem(T3))
            self.assertIs(valid.status, MoveStatus.VALID)
            self.assertEqual(spy.call_count, 0)  # only the local check ran
            repaired = apply_move(T3_S0, Reassign(1, 0, OFF), Problem(T3))
            self.assertIs(repaired.status, MoveStatus.REPAIRED)
            self.assertEqual(spy.call_count, 1)
            self.assertEqual(spy.call_args.args[0], repaired.schedule)  # the FULL candidate

    def test_a_repair_rejected_by_the_full_validation_is_not_returned(self):
        bad = mock.Mock(feasible=False, violations=("forced",))
        with mock.patch.object(metaheuristic, "validate_schedule", return_value=bad):
            result = apply_move(T3_S0, Reassign(1, 0, OFF), Problem(T3))
        self.assertIs(result.status, MoveStatus.REJECTED_REPAIR_FAILED)
        self.assertIsNone(result.schedule)

    def test_local_check_reports_only_what_it_is_asked_about(self):
        broken = [["H", "H"], ["H", "E"], [OFF, OFF]]  # n1 unqualified for H on day 0
        found = hard_violations_local(broken, Problem(T3), [(1, 0)], [(0, "E")])
        self.assertEqual([v.kind for v in found], ["skill", "coverage"])
        self.assertEqual(hard_violations_local(broken, Problem(T3), [(0, 1)], []), [])


class NoAliasingTests(unittest.TestCase):
    def test_input_is_untouched_and_candidate_is_independent(self):
        before = copy.deepcopy(T3_S0)
        result = apply_move(T3_S0, Reassign(1, 0, OFF), Problem(T3))
        self.assertEqual(T3_S0, before)
        result.schedule[0][0] = "ZZZ"  # mutate the candidate...
        result.schedule[1][1] = "ZZZ"
        self.assertEqual(T3_S0, before)  # ...the input does not move


class PropertyTests(unittest.TestCase):
    """Seeded random moves: whatever is returned as usable must be feasible."""

    def _run_moves(self, inst, start, seed, count, swap_probability=0.5):
        P, rng = Problem(inst), random.Random(seed)
        current = [list(r) for r in start]
        statuses = Counter()
        for _ in range(count):
            move = sample_move(current, P, rng, swap_probability)
            before = copy.deepcopy(current)
            result = apply_move(current, move, P)
            self.assertEqual(current, before, "apply_move modified its input")
            statuses[result.status] += 1
            if result.usable:
                assert_feasible(self, result.schedule, inst)
                current = result.schedule  # walk, so later moves see changed states
            else:
                self.assertIsNone(result.schedule)
        return statuses

    def test_small_instances_with_three_seeds(self):
        for case in CASES:
            started = construct_initial_schedule(case.instance, fill_to_demand=False)
            if not started.success:
                continue
            for seed in (0, 1, 2):
                with self.subTest(case=case.case_id, seed=seed):
                    self._run_moves(case.instance, started.schedule, seed, 60)

    def test_public_instance_from_a_coverage_only_start_exercises_repair(self):
        inst = public_instances()["01"]
        start = construct_initial_schedule(inst, fill_to_demand=False).schedule
        statuses = Counter()
        for seed in (0, 1):
            statuses += self._run_moves(inst, start, seed, 400)
        self.assertGreater(statuses[MoveStatus.VALID], 0)
        self.assertGreater(statuses[MoveStatus.REPAIRED], 0)
        self.assertGreater(sum(v for k, v in statuses.items() if k.name.startswith("REJECTED")), 0)

    def test_the_same_seed_gives_the_same_moves_and_other_seeds_do_not(self):
        P = Problem(T2)
        def draw(seed):
            rng = random.Random(seed)
            return [sample_move(T2_S0, P, rng) for _ in range(15)]
        self.assertEqual(draw(3), draw(3))
        self.assertNotEqual(draw(3), draw(4))


class AcceptanceTests(unittest.TestCase):
    def test_acceptance_table_on_t2(self):
        ls = LocalSearch(T2, T2_S0, seed=0)
        self.assertEqual(ls.best_penalty, 1.0)

        # (1) strictly better: becomes current AND best.
        r = ls.try_move(SwapNurses(1, 0, 1))
        self.assertEqual((r.decision, r.penalty), (Decision.IMPROVED_BEST, 0.0))
        best_then = [["E"] * 3, ["L"] * 3, [OFF] * 3]
        self.assertEqual(ls.get_best_solution(), best_then)

        # (2) equal penalty (a plateau move): current moves, best does NOT.
        r = ls.try_move(SwapNurses(0, 0, 1))
        self.assertEqual((r.decision, r.penalty), (Decision.ACCEPTED_NOT_BETTER, 0.0))
        self.assertEqual(ls.current_schedule(), [["L", "E", "E"], ["E", "L", "L"], [OFF] * 3])
        self.assertEqual(ls.get_best_solution(), best_then)

        # (3) worse (E gets an extra nurse on day 0: demand +1): rejected, nothing changes.
        current_before = ls.current_schedule()
        r = ls.try_move(Reassign(2, 0, "E"))
        self.assertEqual((r.decision, r.penalty), (Decision.REJECTED_WORSE, 1.0))
        self.assertEqual(ls.current_schedule(), current_before)
        self.assertEqual(ls.get_best_solution(), best_then)

        # (4) a repaired move goes through the same rule: n0 leaves L on day 0, n2 replaces
        # it -> still penalty 0 -> accepted as current, best untouched.
        r = ls.try_move(Reassign(0, 0, OFF))
        self.assertIs(r.move_result.status, MoveStatus.REPAIRED)
        self.assertEqual((r.decision, r.penalty), (Decision.ACCEPTED_NOT_BETTER, 0.0))
        self.assertEqual(ls.get_best_solution(), best_then)
        self.assertEqual(ls.stats["infeasible_after_eval"], 0)

    def test_best_does_not_share_memory_with_the_current_schedule(self):
        ls = LocalSearch(T2, T2_S0, seed=0)
        ls.try_move(SwapNurses(1, 0, 1))                 # improving: current and best coincide
        best_then = ls.get_best_solution()
        ls._current[0][0] = "ZZZ"                        # corrupt the working schedule in place
        ls._current[2][1] = "ZZZ"
        self.assertEqual(ls.get_best_solution(), best_then)

    def test_tolerance_lets_current_wander_but_never_the_best(self):
        ls = LocalSearch(T2, T2_S0, seed=0, tolerance=1.0)
        ls.try_move(SwapNurses(1, 0, 1))                     # best = 0
        r = ls.try_move(Reassign(2, 0, "E"))                 # penalty 1 <= 0 + 1
        self.assertEqual((r.decision, r.penalty), (Decision.ACCEPTED_NOT_BETTER, 1.0))
        self.assertEqual(ls.current_penalty, 1.0)
        self.assertEqual(ls.best_penalty, 0.0)
        self.assertEqual(ls.get_best_solution(), [["E"] * 3, ["L"] * 3, [OFF] * 3])
        r = ls.try_move(Reassign(2, 1, "L"))                 # would reach penalty 2 > 0 + 1
        self.assertEqual(r.decision, Decision.REJECTED_WORSE)

    def test_non_repairable_move_is_rejected_before_any_evaluation(self):
        ls = LocalSearch(T4, T4_S0, seed=0)
        r = ls.try_move(Reassign(0, 0, OFF))
        self.assertEqual(r.decision, Decision.REJECTED_MOVE)
        self.assertIs(r.move_result.status, MoveStatus.REJECTED_NON_REPAIRABLE)
        self.assertIsNone(r.penalty)
        self.assertEqual(ls.stats["eval_calls"], 0)
        self.assertEqual(ls.current_schedule(), T4_S0)

    def test_an_infeasible_evaluation_is_never_accepted_even_if_it_looks_great(self):
        calls = {"n": 0}

        def lying(schedule, inst):
            calls["n"] += 1
            if calls["n"] == 1:
                return evaluate_schedule(schedule, inst)  # honest for the initial schedule
            return EvaluationResult(False, -1.0, {}, ("fake violation",))

        ls = LocalSearch(T2, T2_S0, seed=0, evaluator=lying)
        ls.run(max_iterations=60)
        self.assertEqual(ls.stats["infeasible_after_eval"], ls.stats["eval_calls"])
        self.assertGreater(ls.stats["eval_calls"], 0)
        self.assertEqual(ls.get_best_solution(), T2_S0)
        self.assertEqual(ls.best_penalty, 1.0)
        self.assertEqual(ls.current_schedule(), T2_S0)

    def test_infeasible_initial_schedule_is_refused(self):
        with self.assertRaises(ValueError):
            LocalSearch(T4, [["E", "E"], ["E", "E"]])  # L is never covered

    def test_run_requires_a_limit(self):
        with self.assertRaises(ValueError):
            LocalSearch(T2, T2_S0).run()


class SearchTests(unittest.TestCase):
    def test_descent_reaches_the_known_optimum_on_t1(self):
        ls = LocalSearch(T1, T1_S0, seed=0)
        ls.run(max_iterations=400)
        self.assertEqual(ls.best_penalty, 0.0)
        self.assertEqual(ls.get_best_solution(), [["E"] * 3, ["E"] * 3])
        self.assertEqual([p for _, p in ls.history][0], 6.0)
        self.assertEqual([p for _, p in ls.history][-1], 0.0)
        self.assertEqual(ls.stats["infeasible_after_eval"], 0)

    def test_same_seed_same_trace(self):
        traces = []
        for _ in range(2):
            ls = LocalSearch(T2, T2_S0, seed=7)
            ls.run(max_iterations=100)
            traces.append((ls.history, ls.get_best_solution(), ls.current_schedule(),
                           dict(ls.decisions)))
        self.assertEqual(traces[0], traces[1])

    def test_best_survives_the_whole_search_untouched(self):
        inst = public_instances()["01"]
        start = construct_initial_schedule(inst).schedule
        ls = LocalSearch(inst, start, seed=0)
        ls.run(max_iterations=150)
        best = ls.get_best_solution()
        snapshot = copy.deepcopy(best)

        # 1) the returned copy is independent of the stored best
        best[0][0] = "ZZZ"
        self.assertEqual(ls.get_best_solution(), snapshot)
        # 2) the stored best is what was evaluated: re-evaluating gives best_penalty
        again = evaluate_schedule(snapshot, inst)
        self.assertTrue(again.feasible)
        self.assertEqual(again.total_penalty, ls.best_penalty)
        assert_feasible(self, snapshot, inst)
        # 3) more search after the snapshot cannot rewrite it
        ls.run(max_iterations=ls.iterations + 50)
        self.assertLessEqual(ls.best_penalty, again.total_penalty)
        if ls.best_penalty == again.total_penalty:
            self.assertEqual(ls.get_best_solution(), snapshot)
        # 4) the search never started from / modified the caller's schedule
        self.assertEqual(start, construct_initial_schedule(inst).schedule)

    def test_every_accepted_schedule_is_feasible_on_public_instances(self):
        for name, inst in public_instances().items():
            with self.subTest(instance=name):
                start = construct_initial_schedule(inst, fill_to_demand=(name != "06"))
                ls = LocalSearch(inst, start.schedule, seed=1)
                ls.run(max_iterations=60)
                self.assertEqual(ls.stats["infeasible_after_eval"], 0)
                self.assertLessEqual(ls.best_penalty, ls.initial_penalty)
                assert_feasible(self, ls.get_best_solution(), inst)
                assert_feasible(self, ls.current_schedule(), inst)

    def test_cost_is_measured_and_evaluation_dominates_the_move(self):
        inst = public_instances()["01"]
        ls = LocalSearch(inst, construct_initial_schedule(inst).schedule, seed=0)
        ls.run(max_iterations=120)
        s = ls.stats
        self.assertGreater(s["eval_calls"], 0)
        self.assertGreater(s["eval_seconds"], 0.0)
        self.assertGreater(s["move_seconds"], 0.0)
        mean_eval = s["eval_seconds"] / s["eval_calls"]
        mean_move = s["move_seconds"] / ls.iterations
        self.assertLess(mean_move, mean_eval)
        self.assertLess(mean_eval, 0.5)  # generous sanity bound (about 3 ms on this machine)


if __name__ == "__main__":
    unittest.main()
