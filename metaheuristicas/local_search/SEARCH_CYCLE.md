# Search cycle: acceptance, best update, termination, time and reproducibility

Code: `metaheuristic.py` (class `Metaheuristic`), `local_search.py`, `initial_solution.py`.
Parameters, defaults, ranges and evidence: `PARAMETERS.md` (generated from the code).

## 1. The cycle

`Metaheuristic(time_deadline, problem_path, **options).run()`:

1. **Read** the instance (`read_problem_instance`: only reads and checks the four top-level keys).
2. **Construct** a feasible schedule (`initial_solution`): mandatory coverage, then optional demand filling.
   It is validated by `validate_schedule` and **published as the best schedule immediately**.
3. **Search** (`LocalSearch`): sample a move (`Reassign` or `SwapNurses`), repair coverage if needed, evaluate with
   `evaluate_schedule`, accept or discard (section 2), until a termination condition fires (section 3).
4. **Final check**: the best schedule is validated once more; `report` records timings and counters.
   If this check ever failed, the initial (validated) schedule would be returned and `fallback_to_initial` set.

If the construction cannot produce a feasible schedule (structurally infeasible instance, or the hard deadline
passes during phase 1) the run ends with an **explicit failure** (`stop_reason` = `init_failed` / `init_timed_out`,
`get_best_solution()` returns `None`); a partial or infeasible schedule is never returned.

## 2. Acceptance of neighbours and update of the best (B = best penalty so far)

| candidate | action |
|---|---|
| rejected by the operator (precondition or non-repairable) | discarded, not evaluated |
| evaluator says infeasible | discarded (counter `infeasible_after_eval`, expected 0) |
| penalty `< B` | new **current and best** |
| `B ≤ penalty ≤ B + tolerance` | new **current** only (default `tolerance = 0`: plateau moves) |
| otherwise | discarded |

The best is an immutable snapshot replaced only on strict improvement; neighbours are built on copies; the
getter returns fresh lists. An iteration is atomic (a candidate is fully accepted or fully discarded), so a stop
can never leave a half-updated best.

## 3. Termination conditions

Checked **before every iteration**, in this order (`LocalSearch.run` returns the reason, reported as `stop_reason`):

1. `optimum_reached`: best penalty is 0 (penalties are ≥ 0, nothing can be better);
2. `max_iterations`: `iterations ≥ max_iterations` (parameter, default none);
3. `stagnation`: `iterations − iteration of last new best ≥ stagnation_limit` (parameter, default none);
4. `deadline`: the soft deadline has passed.

Conditions 1–3 do not read the clock. Failure endings of the construction: `init_failed`, `init_timed_out`,
`deadline_before_construction`.

## 4. Time policy (120 s from the first line of `run()` to the final output)

`budget = min(time_deadline, 120)`; `hard = start + budget`; `soft = start + budget − safety_margin`, with
`safety_margin` defaulting to `min(1 s, 5 % of the budget)` (the rule already used by `milp.py`).

| stage | deadline used | what happens when it fires |
|---|---|---|
| reading | hard (checked right after) | `deadline_before_construction`, no schedule |
| construction, phase 1 (coverage) | **hard**, once per day | explicit failure `init_timed_out` (no feasible schedule exists yet) |
| construction, phase 2 (filling) | **soft**, once per day | filling stops; the coverage-complete schedule is returned, validated |
| search loop | **soft**, once per iteration | loop ends; best is kept |
| final validation + report | — | a few ms, paid by the margin |

The overrun after a deadline is bounded by one iteration (one move and one evaluation, 2–4 ms on the public
instances; it grows with instance size) plus the final validation. Phase 1 uses the hard deadline on purpose:
producing a feasible schedule matters more than keeping the margin. If an exception is raised inside the search,
`run` re-raises it but the best schedule stays available through `get_best_solution()` and the timing is recorded.
`get_best_solution()` may be called at any moment, also from another thread while `run` is going on (tested).

## 5. Reproducibility: what is and is not guaranteed

* One `random.Random(seed)` drives all random choices (move sampling and, with `randomize_initial`, the construction
  tie-breaks). The global `random` module is not used, and no result depends on set/hash order (tested in separate
  processes with different `PYTHONHASHSEED`).
* **Same instance + same parameters + same seed + a clock-independent stop** (`max_iterations`, `stagnation_limit`
  or reaching penalty 0) ⇒ identical trajectory, best schedule, current schedule and counters (tested).
* **With a wall-clock deadline** the sequence of moves is the same, but the number of iterations depends on machine
  speed and load, so the final result can differ between runs. What is guaranteed is that a shorter run is a prefix
  of a longer one (tested). For exact replication of a result, record `report['iterations']` and re-run with
  `max_iterations` set to it.
* Reproducibility is claimed for the same Python version and environment; `seed=None` is explicitly non-reproducible.

## 6. Compatibility with the course template and `tester.py`

Checked by `test_template_compat.py` (12 tests, including the real `tester.py` and a forced `func_timeout` cut).

| template / tester requirement | how it is met |
|---|---|
| headers of `read_problem_instance(self, problem_path)`, `get_best_solution(self)`, `run(self)` unchanged | same headers (tested with `inspect`) |
| `__init__(self, time_deadline, problem_path, **kwargs)`, optional parameters with defaults allowed | the parameters of `PARAMETERS.md` are optional with defaults; `**kwargs` is kept. Unknown keys (e.g. the template's own `mut_prob=0.3`) do not crash: they are ignored with a `UserWarning` and stored in `ignored_options` |
| `run` must keep `self.read_problem_instance(self.problem_path)` | it is the first call inside `run` (tested with a spy) |
| `self.best_solution` holds the best solution so far | it is a list of rows (one per nurse, shift id or `"OFF"`), `None` before the first feasible schedule, updated on construction and on every improvement |
| `get_best_solution()` in the tournament format | independent copy of the best schedule; `None` if none yet (what the template and `tester_1.py` expect; `milp.py` returns `[]` in that case) |
| `tester.py`: `func_timeout(deadline, met.run)` with `deadline == time_deadline` | a normal run ends at `budget − margin`, before the harness cut. If the harness did cut a run (tested with a 60 s budget cut at 1.5 s), the injected exception lands anywhere in `run`; the best is an immutable snapshot replaced atomically, so `get_best_solution()` / `best_solution` are still complete and feasible (or `None` if the cut came before the first feasible schedule). Tested also with cuts of 1–10 ms |

### `tester_1.py` (the version that prints the solution)

It calls three more things on the object, all provided: `termination_reason`, `_validate_schedule(schedule)` (bool) and
`_evaluate_schedule(schedule)` → `(total_cost, penalties)`; and it treats `None` from `get_best_solution()` as "no feasible
solution" (prints `[FALLO] …`). Values of `termination_reason`:

| value | meaning |
|---|---|
| `deadline` | soft deadline reached (the normal ending of a full-budget run) |
| `max_iterations`, `stagnation`, `optimum_reached` | clock-independent stops (see section 3) |
| `init_failed` | the instance is structurally infeasible; no schedule |
| `init_timed_out`, `deadline_before_construction` | the hard deadline passed before a feasible schedule existed; no schedule |
| `interrupted` | the harness cut the run (e.g. `FunctionTimedOut`) or `run` had not finished |
| `error: <ExceptionName>` | an exception went through `run` (the best schedule is still available) |

Sample output of `python tester_1.py -d 5 -i 01.json` (this machine): time 4.754 s / 5 s, stop `deadline`, feasible,
49 × 28, penalty 272 (start 419), breakdown printed. It is tested in `test_template_compat.py`.

Points to be aware of:

* **Files of the zip.** `metaheuristic.py` imports `initial_solution.py`, `local_search.py` and `schedule_evaluator.py`
  (`milp.py` already imports `schedule_evaluator.py`), so they must travel in the same `.zip` / directory as `tester.py`.
  If the tournament only takes `metaheuristic.py`, the modules would have to be merged into it.
* **120 s cap.** `tester.py` defaults to `-d 180`, but the course limit is 120 s per run and the code caps the budget at
  `MAX_RUN_SECONDS = 120`; with `-d 180` the run ends at about 119 s. Change the constant if a longer limit is confirmed.
* `FunctionTimedOut` is only raised by the harness if a run exceeds `deadline`; with the margin this does not happen in
  normal operation (measured: whole-run time below the budget in all tests and in the 81 exploration runs).
