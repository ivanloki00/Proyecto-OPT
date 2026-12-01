# Tournament baselines: random search and genetic algorithm

```
baselines/
  submissions/
    random_search/  metaheuristic.py  tester.py     <- random search baseline
    ga/             metaheuristic.py  tester.py     <- genetic algorithm baseline
  test_baselines.py  conftest.py                    <- 122 tests
  fixtures/  data/public_instances.zip              <- small instances and the seven public ones (tests only)
```

`tester.py` does `from metaheuristic import Metaheuristic`, so each baseline is a file called **`metaheuristic.py`** in its
own folder, next to an unmodified copy of the supplied `tester.py` (the version that prints a report, `tester_1.py`; the tests check its SHA-256). Run it exactly as in
the tester's docstring:

```
cd submissions/ga
python tester.py -d 180 -i /path/to/01.json          # or: --deadline 180 --instance 01.json
```
(`pip install click func_timeout`). It prints instance, time, stop reason, feasibility, dimensions, total penalty and
the nine-component breakdown, or a `[FALLO]` line if there is no solution. Each baseline is a **single self-contained file** (standard library only:
`json`, `random`, `time`) with its own copy of the objective; the tests prove it equals
`schedule_evaluator.evaluate_schedule` and that both files contain the same shared core.

```
pip install pytest click func_timeout
SCHEDULE_EVALUATOR_DIR=/path/to/evaluator pytest -v      # the evaluator is only needed by the tests

python submissions/ga/metaheuristic.py instance.json 10 1   # quick run: file, seconds, seed
```

## Compatibility with tester.py (all tested)
* The tester runs `met.run` through `func_timeout(deadline, met.run)`, i.e. in another thread that is **interrupted by an
  asynchronous exception** at the deadline. The baselines stop by themselves before that: the clock starts at the first
  line of `run()` (before reading the instance) and they stop `min(time_margin, 5% of the budget)` earlier (default
  margin 0.5 s). Real `tester.py -d 5` runs finish in ~4.8 s with exit code 0 and `Motivo parada: time_limit`.
* If the interruption does happen (forced in the tests with `time_margin=-100`), `best_solution` is still a valid schedule:
  it is only ever replaced by a fresh copy, written *before* `best_objective`, so the stored schedule is never worse than
  the recorded objective; the interrupted computation really stops (no zombie work). 10/10 interruptions at random
  moments left valid, consistent results for both algorithms.
* `Metaheuristic(deadline, instance)` is called positionally, which matches `__init__(self, time_deadline, problem_path, ...)`.

## What the report-printing tester needs after `run()` (all tested)
| `tester.py` uses | Implementation |
|---|---|
| `met.get_best_solution()` and `is None` | returns a copy, or `None` when there is no solution (not `[]`: with `[]` the tester would continue and crash on `best_schedule[0]`) |
| `met.termination_reason` | `time_limit`, `max_iterations` / `max_generations` (only when those caps are set), `infeasible_instance`, `external_timeout` (what remains if `func_timeout` interrupts `run()`), `not_run` before running |
| `met._validate_schedule(met.best_solution)` | `bool`, hard constraints only (dimensions, shift ids, skills, coverage); returns `False` instead of raising on malformed input; agrees with `validate_schedule` on well-formed schedules |
| `total, penalties = met._evaluate_schedule(met.best_solution)` | `(float, dict)` with the nine components; total is `inf` if infeasible, exactly like `evaluate_schedule` |

`status` (`ok`, `infeasible_instance`, `no_solution_in_time`) is kept as well.

## Template compliance
Headers of `read_problem_instance(self, problem_path)`, `get_best_solution(self)`, `run(self)` and
`__init__(self, time_deadline, problem_path, ...)` are unchanged (extra optional parameters with defaults plus `**kwargs`).
`run()` keeps the line `self.read_problem_instance(self.problem_path)`. Reading only parses the JSON and prepares data
(tested: it calls no search code). `best_solution` is always replaced, never mutated, and `get_best_solution()` returns an
independent copy (or `None` if there is none, which is what `tester.py` tests for), so it can be called at any time, also while `run()` executes
(tested with a thread).

Time: measured from the start of `run()`; the algorithms stop `min(time_margin, 5% of the budget)` before the deadline
(default margin 0.5 s) and check the clock after every generated schedule / child.

Status (`self.status`): `ok`, `infeasible_instance` (some shift has no qualified nurse or cannot be matched: nothing
is faked, `get_best_solution()` returns `None`), `no_solution_in_time`.

## Shared procedure: random feasible schedule and "fix"
`random_schedule` = `fix` applied to an empty schedule. `fix`, per day: (1) unqualified assignments become OFF;
(2) shifts above `max(demand, 1)` lose random nurses; (3) every uncovered shift gets a qualified nurse (**feasibility**);
(4) shifts below `max(demand, 1)` gain nurses while possible. Steps 3–4 use `acquire`: a random free qualified nurse, or
else a chain of reassignments (augmenting path) that never uncovers or shrinks another shift. Consequences, all tested:
the result always passes `validate_schedule`; `fix` fails only on truly infeasible instances; the preferred demand is
missed only when no assignment can reach it (brute force on 300 random tiny instances: the demand penalty equals the best
achievable); applying `fix` twice changes nothing. Note the target is `max(demand, 1)` because coverage needs a nurse
even where the preferred demand is 0. The random procedure does not look at contract limits, so demand is typically met
exactly and the remaining penalties come from the other terms.

## Genetic algorithm (defaults = the baseline description)
Population 30 feasible individuals (same random procedure). Per generation: binary tournament (two distinct random
individuals, lower objective wins, ties: first drawn) → **10 parents** → 5 pairs; each pair is crossed with **p = 0.7**
(one-point crossover at one nurse's schedule), otherwise copied; each child (copied or crossed) is mutated with
**p = 0.2**, changing **each gene with p = 0.05**; every child is fixed; the best 30 of population + 10 children survive.
Parameters: `population_size`, `num_parents` (even), `crossover_prob`, `mutation_prob`, `gene_mutation_prob`,
`max_generations`, `seed`.

Interpretation choices where the statement is open (please confirm with the course staff if it matters):
* **Crossover cut:** nurse `i` and cut day `c ∈ [1, N-1]` over the row-major genome: child 1 = rows of parent 1 before `i`,
  row `i` = parent 1 up to `c` + parent 2 from `c`, rows of parent 2 after `i`; child 2 is the mirror (hand-checked test).
* **Mutation values:** a mutated gene becomes a *different* value among OFF and the shifts that nurse is qualified for
  (a fully random value would mostly be unqualified and erased by the fix).
* **Parent selection:** with replacement; survivors by truncation, duplicates are not removed, so the population can lose
  diversity.

## Observed behaviour (observed, not guaranteed; 5 s per run, seeds 1 and 2, objective values)

| instance | random search | GA | work done in 5 s (RS schedules / GA generations) |
|---|---|---|---|
| 01 | 637, 648 | 560, 564 | ≈2200–2400 / ≈510–530 |
| 04 | 750, 743 | 667, 649 | ≈2200–2400 / ≈510–530 |
| 06 | 980, 1001 | 821, 792 | ≈1800 / ≈300 |

For reference, the feasible initialisation of `nurse_heuristic/` alone scores 460 / 551 / 1331 on the same instances
(deterministic, a few milliseconds): better than both baselines on 01 and 04 but **worse on 06** (I have not
investigated why). So the initialisation alone does not dominate the baselines; I have not yet measured
the local search against them on all instances.

## Things to know
* The processing order of shifts inside `fix` does not change the outcome: I measured scarcest-first against
  scarcest-last (same time ≈1.3 ms/schedule, same demand penalty) and removed the ordering to keep the code simple.
* The embedded objective ignores `days_off_requests` outside `0..N-1`, whereas `evaluate_schedule` raises `IndexError`
  (or wraps negative days). They agree on every in-horizon instance; see `nurse_eval_tests`.
* Your uploaded `milp.py` does `from schedule_evaluator import weekend_pairs`, but the `schedule_evaluator.py` I was given
  defines only the private `_weekends`: with that file the import fails. I could not run the MILP either (`ortools` is
  not installed here), so `milp.py` is untested.
