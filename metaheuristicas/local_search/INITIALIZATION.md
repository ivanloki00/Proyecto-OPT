# Feasible initialization (simple metaheuristic, step 1)

Files: `initial_solution.py` (code), `test_initial_solution.py` (tests).
Entry point: `construct_initial_schedule(instance, use_augmenting=True, fill_to_demand=True, seed=None, evaluate=False)`.
It returns a `ConstructionResult`; `success=False` means **no schedule is returned** (`schedule is None`).

## 1. Idea in one paragraph

The two hard rules (≥ 1 qualified nurse per (day, shift); at most one shift per nurse and day) never link
different days and do not depend on the day. For one day, "give every shift a different qualified nurse"
is a bipartite matching between shifts and nurses. So: feasibility is a property of the
(skill, shift) structure, it is the same on every day, and it can be decided with a tiny greedy rule plus
one repair step.

## 2. Construction order

**Phase 1 – mandatory coverage (hard rules).** For `day = 0 … D-1`:

1. Shift order: **fewest qualified nurses first** (scarcity); ties by position in the file.
2. For each shift pick, among the qualified nurses *still free that day*, the one with the smallest tuple

   | # | criterion | why |
   |---|-----------|-----|
   | 1 | **flexibility** = number of shifts the nurse is qualified for (smaller first) | specialists go first, flexible nurses stay available for later shifts → *do not hinder subsequent coverage* |
   | 2 | **requested off** (day-off or shift-off request for that slot; 0 before 1) | soft preference, only a tie-break |
   | 3 | **relative load** = assignments so far / `max_assignments` | spreads work in proportion to each contract |
   | 4 | nurse id (default) or a per-day random rank if `seed` is given | determinism / diversity |

3. Because every shift receives a *distinct* nurse and each nurse is written in one cell per day,
   "one shift per nurse and day" holds by construction.

**Phase 2 – optional demand filling (soft only, `fill_to_demand=True`).** Same shift order and same rule
(criterion 2 is a hard filter here). A nurse is eligible only if free that day, qualified, below
`max_assignments`, and without a day-off / shift-off request for that slot. If nobody is eligible the demand
stays unmet. It can never break feasibility (coverage only needs ≥ 1). Streaks, weekends and patterns are
deliberately ignored: they are for the later local search.

## 3. When there is no candidate

For a shift with no free qualified nurse:

1. **Augmenting step** (`use_augmenting=True`): try to move an already placed nurse to another shift they
   are qualified for, recursively (Kuhn's augmenting path). If it works, coverage continues.
2. If it fails, a **Hall violation** has been found: a set of *k* shifts whose union of qualified nurses has
   fewer than *k* nurses. The instance is **structurally infeasible**. Construction returns
   `success=False` with a `CoverageDiagnostic` (shifts involved, the nurses that could cover them, affected days,
   `proven_infeasible=True`). Examples: a shift whose skill nobody has; more shifts than nurses.
3. With `use_augmenting=False` (plain greedy, for study) the diagnostic has `proven_infeasible=False`:
   greedy is stuck, the instance may still be feasible.

All days are processed even after a failure, and identical failures are grouped by day.

## 4. Verification, failure and timing

* After construction, `schedule_evaluator.validate_schedule` is called on the external representation
  (list of lists with `"OFF"`). If it rejects the schedule, the result is a **failure** (`failure_reason`
  says "independent validator rejected…"); the construction logic is never trusted on its own.
* Never returned as success: infeasible schedules. On failure `schedule`, `validation` and `evaluation` are `None`.
* `ConstructionResult.seconds` = construction time; `validation_seconds` = validator time; `total_seconds` = sum.
  Malformed instances raise `ValueError` (input error, distinct from "infeasible instance").

## 5. Results on the seven public instances

`python initial_solution.py 01.json … 07.json` (default options, evaluated with `evaluate_schedule`):

| instance | ok | build s | validate s | coverage assign. | fill assign. | unmet demand | total penalty |
|---|---|---|---|---|---|---|---|
| 01 | True | 0.0048 | 0.0004 | 140 | 450 | 150 | 419 |
| 02 | True | 0.0049 | 0.0004 | 140 | 440 | 160 | 515 |
| 03 | True | 0.0058 | 0.0004 | 140 | 405 | 195 | 459 |
| 04 | True | 0.0044 | 0.0005 | 140 | 370 | 230 | 514 |
| 05 | True | 0.0049 | 0.0004 | 140 | 389 | 211 | 471 |
| 06 | True | 0.0082 | 0.0004 | 140 | 612 | 0 | 1170 |
| 07 | True | 0.0084 | 0.0004 | 140 | 585 | 27 | 1053 |

All seven are feasible and none needed the augmenting step (plain greedy is enough); no unresolved cases.
The quality of this starting point was **not** tuned (it is only the seed for the local search).
Notes: in 01 the unmet demand (150) equals Σdemand − Σ`max_assignments` = 740 − 590, which is a lower bound on
demand + assignment penalties for that instance. In 07 only two head nurses (maximums 20 and 10) must cover DH
on all 28 days; that is what motivated the relative-load criterion (the first version split 14/14 and pushed
one of them above his maximum).

## 6. Tests (`python -m unittest test_initial_solution`)

Set `NURSE_INSTANCES` to the zip or folder with the 7 instances if they are not in a default location
(`public_instances.zip`, `public_instances/`, `problem_instances/…`).

* All small hand-calculated instances are constructed and checked by an independent checker plus the validator;
  the two structurally infeasible ones (H03: 1 nurse for 2 shifts, H05: nobody holds the skill) must fail with the
  exact Hall diagnostic.
* The 7 public instances: feasible, validated twice, < 5 s, deterministic, seeds reproducible and feasible.
* A 3-shift / 3-nurse instance where plain greedy gets stuck and the augmenting step recovers; another where
  the scarcity order is what makes plain greedy succeed; the validator is mocked to reject, forcing a failure result.
* Phase 2 never exceeds `max_assignments` and never uses a requested day/shift off.
