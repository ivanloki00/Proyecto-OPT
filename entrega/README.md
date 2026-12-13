# Nurse Rostering: code submission

## Submitted methods

| File | Content |
|---|---|
| `milp.py` | Class `MILP`, built with OR-Tools `pywraplp`. The default solver is CBC, which was the best solver in the 120 s benchmark. |
| `metaheuristic.py` | Class `Metaheuristic`: Variable Neighbourhood Search with tabu search as its local search. Its defaults are the best configuration found in the tuning experiments. |
| `experiments_milp.py` | Solver selection (SCIP, CBC, HiGHS), model size, and statistical analysis. |
| `experiments_metaheuristic.py` | Operator and hyperparameter tuning (grid search plus random search), comparison against local search and the tournament baselines, and statistical analysis. |

Both classes follow the template interface:

- `__init__(time_deadline, problem_path, **optional)`
- `read_problem_instance` (reads the file only)
- `run`
- `get_best_solution`, which returns a list of lists of shift ids, with `"OFF"` for a day off.

Both run single-threaded and write nothing to disk. The one exception is the HiGHS solver, which is used only in the solver-selection experiment.

## Supporting files

- `experiments_common.py`: shared experiment logic.
- `runner.py`: runs each trial in a separate process with an end-to-end 120 s limit.
- `protocol.py`: seeds, either `2026 + 1000·instance + repetition`, or one per instance and repetition shared by all configurations.
- `schedule_evaluator.py`: the independent evaluator, used to compute the objective.
- `metaheuristic_local_search.py`, `metaheuristic_bl_rs.py` and `metaheuristic_bl_ga.py`: methods used for comparison.
- `instances/`: the 7 public instances.
- `resultados/`: the results obtained.

## How to run

```bash
pip install -r requirements.txt        # ortools, click, func_timeout, scipy/pandas for the analysis

# One run, as in the tournament
python tester.py -d 120 -i instances/01.json            # metaheuristic
python tester.py -d 120 -i instances/01.json --milp     # MILP

# MILP experiments
python experiments_milp.py --stage size
python experiments_milp.py --stage solvers               # 3 solvers × 7 instances × 3 reps × 120 s
python experiments_milp.py --stage analyze --results resultados/resultados_benchmark.jsonl

# Metaheuristic experiments
python experiments_metaheuristic.py --stage tuning       # operators + grid + random search on 01 and 06
python experiments_metaheuristic.py --stage comparison   # VNS vs LS vs RS vs GA, 7 instances × 10 reps
python experiments_metaheuristic.py --stage analyze --results resultados/resultados_benchmark.jsonl

# Smoke test (a few seconds per run; checks that everything works)
python experiments_milp.py --stage solvers --quick
python experiments_metaheuristic.py --stage tuning --quick
```

The results are written to JSONL files, one line per run. An interrupted experiment resumes without repeating runs that are already saved. Failed runs (`INFEASIBLE`, `NO_SOLUTION`, `TIMEOUT`, `ERROR`) are kept and score `inf`.
