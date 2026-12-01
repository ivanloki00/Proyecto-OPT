# Local neighbourhoods and simple descent (step 2)

Code: section 3 of `metaheuristic.py` (formerly `local_search.py`), tests: `test_local_search.py`, cost table: `benchmark_local_search.py`.
No GA / VNS / ALNS: two operators, one acceptance rule, random sampling with a seed.

## 1. Operators and preconditions

| operator | what it does | preconditions (reject if violated) |
|---|---|---|
| `Reassign(nurse, day, value)` | one cell becomes `OFF` or a shift | indices in range · `value` is OFF or a known shift · the nurse is qualified for it · it changes the cell |
| `SwapNurses(day, a, b)` | two nurses exchange their cells on one day | indices in range · `a ≠ b` · cells differ · **each nurse that receives a shift is qualified** |

* **Uniqueness** (one shift per nurse and day) cannot be violated: a cell holds one value and operators only overwrite cells.
* **Coverage**: a swap never changes how many nurses staff each (day, shift), so it never needs repair. A `Reassign` that takes a
  nurse off a shift can leave that slot empty → local check → repair or rejection.
* Every move builds a **full independent copy**; the input schedule is never modified.

Rejection statuses: `REJECTED_INDEX`, `_UNKNOWN_SHIFT`, `_SKILL`, `_NOOP`, `_COVERAGE` (repair disabled), `_NON_REPAIRABLE`, `_REPAIR_FAILED`.
Accepted statuses: `VALID`, `REPAIRED`.

## 2. Hard check after each move, and repair

1. **Local check** (`hard_violations_local`): only the changed cells (known shift, qualified) and the (day, shift) slots whose
   staffing changed (≥ 1 qualified nurse). Cost ≈ 0.014 ms per move including everything but evaluation.
2. **Repair procedure** (only for a lost coverage), per uncovered slot:
   1. candidates = nurses other than the moved one that are `OFF` that day and qualified for the shift;
   2. choose the minimum of `(requested_off, relative_load, nurse id)` — `requested_off` = 1 if they asked that day/shift off,
      `relative_load` = days worked / `max_assignments`;
   3. assign them the shift (it is part of the same compound move).
   No candidate → `REJECTED_NON_REPAIRABLE`.
3. After a repair the **whole schedule is re-validated** with `validate_schedule`; if it fails the move is rejected
   (`REJECTED_REPAIR_FAILED`). Plain valid moves only get the local check, and then the evaluation below.

## 3. Acceptance logic (`LocalSearch.try_move`)

The candidate is evaluated with `evaluate_schedule`, which also validates the whole schedule again. With `B` = best penalty so far:

| outcome | decision | effect |
|---|---|---|
| operator rejected the move | `REJECTED_MOVE` | nothing evaluated, nothing changes |
| evaluator says infeasible | `REJECTED_INFEASIBLE` | discarded and counted (`infeasible_after_eval`, must be 0) |
| penalty `< B` | `IMPROVED_BEST` | becomes current **and** best |
| `B ≤ penalty ≤ B + tolerance` | `ACCEPTED_NOT_BETTER` | becomes current only (plateau move; default `tolerance = 0`) |
| otherwise | `REJECTED_WORSE` | nothing changes |

Best preservation: the best is stored as an **immutable tuple of tuples**, replaced only on a strict improvement;
`get_best_solution()` and `current_schedule()` return fresh lists. Neighbours are always built on copies.
With `tolerance = 0` current never exceeds the best penalty; with `tolerance > 0` current may wander and the best stays put
(tested). Seeds: `LocalSearch(seed=…)` + `sample_move` use one `random.Random`, so a seed fixes the whole trace.

## 4. Cost and effect (10 s per instance, seed 0, start = the feasible construction)

`python benchmark_local_search.py 01.json … 07.json --seconds 10 --seed 0`

| inst | start | best | evals | ms/eval | ms/move | repaired | ms/repair | improved | plateau | worse | op-rejected | infeasible-eval | final valid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 419 | 246 | 5073 | 1.94 | 0.014 | 45/45 | 0.412 | 111 | 975 | 3987 | 1189 | 0 | True |
| 02 | 515 | 290 | 4991 | 1.97 | 0.014 | 42/42 | 0.437 | 155 | 1052 | 3784 | 1174 | 0 | True |
| 03 | 459 | 263 | 5184 | 1.90 | 0.013 | 46/46 | 0.404 | 120 | 1285 | 3779 | 1400 | 0 | True |
| 04 | 514 | 322 | 5143 | 1.91 | 0.014 | 44/44 | 0.413 | 127 | 1203 | 3813 | 1418 | 0 | True |
| 05 | 471 | 296 | 5102 | 1.92 | 0.015 | 61/61 | 0.425 | 121 | 1127 | 3854 | 1393 | 0 | True |
| 06 | 1170 | 418 | 2952 | 3.35 | 0.013 | 17/17 | 0.397 | 345 | 411 | 2196 | 557 | 0 | True |
| 07 | 1053 | 441 | 3043 | 3.25 | 0.015 | 34/36 | 0.424 | 316 | 442 | 2285 | 554 | 0 | True |

Reading it: evaluation (2–3 ms) is ~150× the cost of building and checking a move, and repair (including its full
validation) costs ~0.4 ms. About 500 evaluations per second is the throughput limit, so the search is evaluator-bound;
`LocalSearch(evaluator=…)` accepts a faster incremental evaluator that can be verified against `evaluate_schedule`.
Times depend on the machine. These are single runs; no claim is made about quality versus the MILP, and for 01 the
lower bound from demand versus maximum assignments is 150, so 246 is not known to be near-optimal.

## 5. Tests (`python -m unittest test_local_search`, needs `NURSE_INSTANCES` for the public-instance ones)

* **Effect on the breakdown** (hand-calculated): `Reassign` on T1 takes `{demand 1, assignments 1, working_streaks 4}` (6) to `{}` (0), and
  back to `{demand 1, assignments 1, working_streaks 1}` (3); a swap on T2 removes `unwanted_patterns 1` and keeps demand.
* **Rejected / repaired / non-repairable**: nine precondition cases; a repairable loss (replacement n2); repair disabled; only-skill-holder; busy
  replacement; the replacement rule; full re-validation called exactly once for repairs and never for plain valid moves; a forced validator rejection.
* **Never infeasible**: seeded random walks (3 seeds on all small instances; 2 seeds × 400 moves on instance 01 starting from a coverage-only
  schedule so repairs happen) check every usable result with an independent checker; the search counts `infeasible_after_eval == 0`; a
  "lying" evaluator that reports infeasible schedules with penalty −1 never gets accepted.
* **Best preserved**: scripted acceptance table, tolerance wandering, mutation of the returned copy and of the internal current schedule.
* Verified by 13 deliberate bugs in a copy of the local search code (e.g. skipped coverage check, no re-validation, aliased best, accepting
  worse or infeasible moves): all detected.
