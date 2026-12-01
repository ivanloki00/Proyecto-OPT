"""Tests for the two tournament baselines (random search and GA).

Run:  pytest -v      (SCHEDULE_EVALUATOR_DIR=/path/to/evaluator if schedule_evaluator.py is not in the parent folder)

The baselines are self-contained (they carry their own copy of the objective), so the tests prove that the
copy is exact by comparing against the project's ``schedule_evaluator`` and validate every returned schedule
with ``validate_schedule``.
"""
from __future__ import annotations

import ast
import inspect
import itertools
import json
import random
import re
import threading
import time
import zipfile
from pathlib import Path

import pytest

import importlib.util
import subprocess
import sys

from schedule_evaluator import evaluate_schedule, validate_schedule

HERE = Path(__file__).parent
SUBMISSIONS = HERE / "submissions"
TESTER_SHA256 = "d940a897befac3dc41d3730540b55cd029965a606be203a2fb7118353bd3385f"      # the tester.py supplied with the project (tester_1.py), unmodified


def _load(alias, relative):
    """Both submissions are called metaheuristic.py (as tester.py requires), so load them under distinct aliases."""
    spec = importlib.util.spec_from_file_location(alias, HERE / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


rs = _load("baseline_random_search", "submissions/random_search/metaheuristic.py")
ga = _load("baseline_ga", "submissions/ga/metaheuristic.py")

FIXTURES = HERE / "fixtures"
ZIP = HERE / "data" / "public_instances.zip"
PUBLIC = [f"{i:02d}" for i in range(1, 8)]
INFEASIBLE = ["infeasible_no_skill", "infeasible_more_shifts_than_nurses", "infeasible_hall"]
EVALUATOR_UNSAFE = ["requests_outside_days_off_7", "requests_outside_days_off_negative_7"]   # evaluator bug (see README)
FEASIBLE_SMALL = sorted(p.stem for p in FIXTURES.glob("*.json") if p.stem not in INFEASIBLE)
MODULES = [pytest.param(rs, id="random_search"), pytest.param(ga, id="ga")]


@pytest.fixture(scope="session")
def public_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("public")
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(out)
    return out


def instance_path(name, public_dir):
    return str(public_dir / f"{name}.json") if name in PUBLIC else str(FIXTURES / f"{name}.json")


def load(name, public_dir):
    return json.loads(Path(instance_path(name, public_dir)).read_text())


def build(module, name, public_dir, deadline=30, **kw):
    return module.Metaheuristic(deadline, instance_path(name, public_dir), **kw)


def assert_valid(schedule, instance):
    """Format + hard constraints, via the project validator and a second local check."""
    assert isinstance(schedule, list) and all(isinstance(r, list) for r in schedule)
    assert all(isinstance(c, str) for r in schedule for c in r)
    assert len(schedule) == len(instance["nurses"])
    assert all(len(r) == instance["number_of_days"] for r in schedule)
    result = validate_schedule(schedule, instance)
    assert result.feasible, result.violations
    skill = {s["shift_id"]: s["needed_skill"] for s in instance["shifts"]}
    for n, row in enumerate(schedule):
        for cell in row:
            assert cell == "OFF" or skill[cell] in instance["nurses"][n]["skills"]


def random_grid(rng, instance, p_work):
    ids = [s["shift_id"] for s in instance["shifts"]]
    return [[rng.choice(ids) if rng.random() < p_work else "OFF" for _ in range(instance["number_of_days"])]
            for _ in instance["nurses"]]


# --------------------------------------------------------------------------- template compliance
@pytest.mark.parametrize("module", MODULES)
def test_template_compliance(module):
    cls = module.Metaheuristic
    params = lambda f: list(inspect.signature(f).parameters)
    assert params(cls.read_problem_instance) == ["self", "problem_path"]
    assert params(cls.get_best_solution) == ["self"]
    assert params(cls.run) == ["self"]
    init = inspect.signature(cls.__init__)
    assert list(init.parameters)[:3] == ["self", "time_deadline", "problem_path"]
    assert any(p.kind is inspect.Parameter.VAR_KEYWORD for p in init.parameters.values())
    for name, p in init.parameters.items():                      # everything after problem_path is optional
        if name not in ("self", "time_deadline", "problem_path") and p.kind is not inspect.Parameter.VAR_KEYWORD:
            assert p.default is not inspect.Parameter.empty, name
    source = inspect.getsource(cls.run)
    assert "self.read_problem_instance(self.problem_path) #You should keep this line. Otherwise, disqualified from the tournament" in source
    imports = {a.name.split(".")[0] for n in ast.walk(ast.parse(Path(module.__file__).read_text()))
               if isinstance(n, ast.Import) for a in n.names}
    imports |= {n.module.split(".")[0] for n in ast.walk(ast.parse(Path(module.__file__).read_text()))
                if isinstance(n, ast.ImportFrom)}
    assert imports <= {"json", "random", "time", "sys"}, imports  # standard library only, no evaluator dependency


@pytest.mark.parametrize("module", MODULES)
def test_extra_kwargs_are_accepted(module, public_dir):
    assert build(module, "hard_basic", public_dir, foo=1, bar="x") is not None


@pytest.mark.parametrize("module", MODULES)
def test_read_problem_instance_does_not_search(module, public_dir, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("search work done while reading the instance")
    for attr in ("fix", "random_schedule", "total", "breakdown"):
        monkeypatch.setattr(module._Model, attr, boom)
    algorithm = build(module, "01", public_dir)
    algorithm.read_problem_instance(algorithm.problem_path)
    assert algorithm.best_solution is None and algorithm.get_best_solution() is None


def test_shared_core_is_identical_in_both_files():
    cores = []
    for module in (rs, ga):
        text = Path(module.__file__).read_text()
        cores.append(text[text.index("# ===== BEGIN SHARED CORE"):text.index("# ===== END SHARED CORE")])
    assert cores[0] == cores[1]


# --------------------------------------------------------------------------- the embedded objective
@pytest.mark.parametrize("name", [n for n in FEASIBLE_SMALL if n not in EVALUATOR_UNSAFE] + PUBLIC)
def test_objective_equals_the_standard_evaluator(name, public_dir):
    inst = load(name, public_dir)
    model = rs._Model(inst)
    rng = random.Random(7)
    grids = [random_grid(rng, inst, p) for p in (0.1, 0.5, 0.9) for _ in range(8)]        # include infeasible ones
    grids += [model.random_schedule(rng) for _ in range(4)]
    for grid in grids:
        assert model.breakdown(grid) == dict(evaluate_schedule(grid, inst).penalties)


def test_objective_models_are_identical_across_files(public_dir):
    inst = load("01", public_dir)
    rng = random.Random(3)
    a, b = rs._Model(inst), ga._Model(inst)
    for _ in range(5):
        grid = random_grid(rng, inst, 0.4)
        assert a.breakdown(grid) == b.breakdown(grid)


# --------------------------------------------------------------------------- the fix procedure
@pytest.mark.parametrize("name", FEASIBLE_SMALL + PUBLIC)
def test_fix_repairs_arbitrary_schedules(name, public_dir):
    inst = load(name, public_dir)
    model = rs._Model(inst)
    for seed, p in enumerate((0.0, 0.2, 0.6, 1.0)):
        rng = random.Random(seed)
        grid = random_grid(rng, inst, p)                       # many unqualified cells, holes, surplus
        assert model.fix(grid, rng)
        assert_valid(grid, inst)
        for d in range(inst["number_of_days"]):                # between 1 and max(demand, 1) on every shift
            for s, shift in enumerate(inst["shifts"]):
                c = sum(row[d] == shift["shift_id"] for row in grid)
                assert 1 <= c <= max(shift["demand"][d], 1)
        again = [r[:] for r in grid]                           # "if possible": nothing left to improve
        assert model.fix(again, random.Random(99)) and again == grid


def _tiny_instance(rng):
    skills = ["A", "B", "C"]
    nurses = [{"nurse_id": i, "skills": rng.sample(skills, rng.randint(0, 3))} for i in range(rng.randint(1, 4))]
    shifts = [{"shift_id": f"S{k}", "needed_skill": rng.choice(skills), "demand": [rng.randint(0, 3), rng.randint(0, 3)]}
              for k in range(rng.randint(1, 3))]
    return {"number_of_days": 2, "skills": skills, "shifts": shifts, "nurses": nurses}


def _best_day_demand(inst, day):
    """Brute force: minimum demand deviation over covering assignments of one day (None if none covers)."""
    ids = [s["shift_id"] for s in inst["shifts"]]
    options = [["OFF"] + [sid for sid, s in zip(ids, inst["shifts"]) if s["needed_skill"] in n["skills"]]
               for n in inst["nurses"]]
    best = None
    for combo in itertools.product(*options):
        if all(sid in combo for sid in ids):
            dev = sum(abs(combo.count(sid) - s["demand"][day]) for sid, s in zip(ids, inst["shifts"]))
            best = dev if best is None else min(best, dev)
    return best


def test_fix_reaches_the_best_possible_demand_and_detects_infeasibility_bruteforce():
    rng = random.Random(2026)
    feasible = infeasible = 0
    for _ in range(300):
        inst = _tiny_instance(rng)
        # coverage forces >= 1 nurse per shift, so the comparable target is max(demand, 1): rewrite the demands
        inst_eff = json.loads(json.dumps(inst))
        for s in inst_eff["shifts"]:
            s["demand"] = [max(v, 1) for v in s["demand"]]
        best = [_best_day_demand(inst_eff, d) for d in range(2)]
        model = rs._Model(inst_eff)
        schedule = model.random_schedule(random.Random(1))
        if None in best:
            infeasible += 1
            assert schedule is None
        else:
            feasible += 1
            assert schedule is not None
            assert model.breakdown(schedule)["demand"] == sum(best)
    assert feasible > 60 and infeasible > 60


@pytest.mark.parametrize("name", PUBLIC)
def test_random_schedule_on_public_instances(name, public_dir):
    inst = load(name, public_dir)
    model = rs._Model(inst)
    seen = set()
    for seed in range(4):
        schedule = model.random_schedule(random.Random(seed))
        assert_valid(schedule, inst)
        seen.add(json.dumps(schedule))
        for d in range(inst["number_of_days"]):
            for s, shift in enumerate(inst["shifts"]):
                holders = sum(row[d] == shift["shift_id"] for row in schedule)
                target = max(shift["demand"][d], 1)
                assert holders <= target
                if holders < target:                           # short only if every qualified nurse is already busy
                    assert all(schedule[n][d] != "OFF" for n in model.qual[s])
    assert len(seen) == 4, "different seeds must give different schedules"


# --------------------------------------------------------------------------- infeasible instances
@pytest.mark.parametrize("module", MODULES)
@pytest.mark.parametrize("name", INFEASIBLE)
def test_infeasible_instances_are_reported_not_faked(module, name, public_dir):
    algorithm = build(module, name, public_dir, deadline=5, seed=1)
    t = time.monotonic()
    algorithm.run()
    assert time.monotonic() - t < 1.0
    assert algorithm.status == "infeasible_instance"
    assert algorithm.best_solution is None and algorithm.get_best_solution() is None


# --------------------------------------------------------------------------- random search
def test_random_search_keeps_the_best_of_the_generated_schedules(public_dir):
    inst = load("01", public_dir)
    algorithm = build(rs, "01", public_dir, seed=5, max_iterations=25)
    algorithm.run()
    assert algorithm.status == "ok" and algorithm.iterations == 25
    model = rs._Model(inst)
    rng = random.Random(5)                                     # replay the same stream independently
    totals = [evaluate_schedule(s, inst).total_penalty for s in (model.random_schedule(rng) for _ in range(25))]
    assert algorithm.best_objective == min(totals)
    best = algorithm.get_best_solution()
    assert_valid(best, inst)
    assert evaluate_schedule(best, inst).total_penalty == algorithm.best_objective
    values = [v for _, v in algorithm.history]
    assert values == sorted(values, reverse=True) and len(set(values)) == len(values)


def test_random_search_is_reproducible_with_a_seed(public_dir):
    runs = []
    for _ in range(2):
        algorithm = build(rs, "02", public_dir, seed=11, max_iterations=15)
        algorithm.run()
        runs.append((algorithm.get_best_solution(), [v for _, v in algorithm.history]))
    assert runs[0] == runs[1]


# --------------------------------------------------------------------------- genetic algorithm: structure
def test_ga_generation_structure_matches_the_baseline_description(public_dir):
    inst = load("01", public_dir)
    algorithm = build(ga, "01", public_dir, seed=3, max_generations=5)
    algorithm.run()
    assert algorithm.status == "ok" and algorithm.generation == 5
    assert len(algorithm.population) == 30
    assert algorithm.stats["children"] == 5 * 10                              # 10 children per generation
    assert algorithm.stats["crossovers"] + algorithm.stats["copies"] == 5 * 5  # 10 parents -> 5 pairs
    assert algorithm.evaluations == 30 + 50
    fitness = [f for f, _ in algorithm.population]
    assert fitness == sorted(fitness)                                          # best first
    for f, schedule in algorithm.population:                                   # every individual feasible, f exact
        assert_valid(schedule, inst)
        assert evaluate_schedule(schedule, inst).total_penalty == f
    assert algorithm.best_objective == fitness[0]
    assert algorithm.population[0][1] == algorithm.best_solution
    values = [v for _, v in algorithm.history]
    assert values == sorted(values, reverse=True)


def test_ga_best_solution_is_isolated_from_the_population(public_dir):
    algorithm = build(ga, "01", public_dir, seed=4, max_generations=2)
    algorithm.run()
    best = algorithm.population[0][1]
    assert best == algorithm.best_solution and best is not algorithm.best_solution
    saved = [row[:] for row in algorithm.best_solution]
    for row in best:                                           # damaging a population member...
        row[0] = "CORRUPTED"
    assert algorithm.best_solution == saved                    # ...cannot damage the stored best


def test_ga_is_elitist_and_reproducible(public_dir):
    base = build(ga, "03", public_dir, seed=8, max_generations=0)
    base.run()
    start_best = min(f for f, _ in base.population)
    assert base.best_objective == start_best and len(base.population) == 30
    longer = build(ga, "03", public_dir, seed=8, max_generations=8)
    longer.run()
    assert longer.best_objective <= start_best                                 # same initial population (same seed)
    assert longer.best_objective == longer.population[0][0]
    again = build(ga, "03", public_dir, seed=8, max_generations=8)
    again.run()
    assert [f for f, _ in again.population] == [f for f, _ in longer.population]
    assert again.get_best_solution() == longer.get_best_solution()


def test_ga_parameter_validation(public_dir):
    with pytest.raises(ValueError):
        build(ga, "hard_basic", public_dir, num_parents=9)
    with pytest.raises(ValueError):
        build(ga, "hard_basic", public_dir, population_size=1)


# --------------------------------------------------------------------------- genetic operators (controlled randomness)
class ScriptedRng:
    """randrange() returns scripted values, so operators can be checked by hand."""

    def __init__(self, *values):
        self.values = list(values)
        self.calls = []

    def randrange(self, *args):
        self.calls.append(args)
        return self.values.pop(0)


def test_one_point_crossover_hand_derived():
    """Parents 3 nurses x 4 days; cut at nurse 1, after day 2 => rows 0 from p1, row 1 = p1[:2]+p2[2:], row 2 from p2."""
    p1 = [list("AAAA"), list("BBBB"), list("CCCC")]
    p2 = [list("dddd"), list("eeee"), list("ffff")]
    rng = ScriptedRng(1, 2)
    c1, c2 = ga.Metaheuristic._crossover(p1, p2, rng)
    assert c1 == [list("AAAA"), list("BBee"), list("ffff")]
    assert c2 == [list("dddd"), list("eeBB"), list("CCCC")]
    assert rng.calls == [(3,), (1, 4)]                         # nurse in [0,3), cut day in [1,4)
    c1[0][0] = "X"; c2[2][0] = "Y"                             # children are new objects, parents untouched
    assert p1[0][0] == "A" and p1[2][0] == "C" and p2[2][0] == "f"


def test_binary_tournament_picks_the_lower_objective(monkeypatch):
    population = [(50, "a"), (10, "b"), (30, "c"), (30, "d")]

    class Rng:
        def __init__(self, pairs):
            self.pairs = list(pairs)

        def sample(self, seq, k):
            assert k == 2 and list(seq) == [0, 1, 2, 3]
            return self.pairs.pop(0)

    rng = Rng([(0, 1), (1, 0), (2, 3), (3, 2), (0, 2)])
    pick = lambda: ga.Metaheuristic._tournament(population, rng)[1]
    assert [pick() for _ in range(5)] == ["b", "b", "c", "d", "c"]            # ties: the first drawn wins


def test_mutation_rate_and_validity(public_dir):
    inst = load("01", public_dir)
    algorithm = build(ga, "01", public_dir, seed=1)
    algorithm.read_problem_instance(algorithm.problem_path)
    model = algorithm.model
    schedule = model.random_schedule(random.Random(0))
    rng = random.Random(4)
    mutant = [r[:] for r in schedule]
    algorithm._mutate(mutant, rng)
    changed = [(n, d) for n in range(model.n_nurses) for d in range(model.n_days) if mutant[n][d] != schedule[n][d]]
    rate = len(changed) / (model.n_nurses * model.n_days)
    assert 0.035 < rate < 0.065, rate                                          # 5% of the genes
    for n, d in changed:
        assert mutant[n][d] in model.options[n]                                # OFF or a qualified shift
    algorithm.gene_mutation_prob = 1.0
    everything = [r[:] for r in schedule]
    algorithm._mutate(everything, random.Random(5))
    assert all(everything[n][d] != schedule[n][d] for n in range(model.n_nurses) for d in range(model.n_days)
               if len(model.options[n]) > 1)
    algorithm.gene_mutation_prob = 0.0
    untouched = [r[:] for r in schedule]
    algorithm._mutate(untouched, random.Random(6))
    assert untouched == schedule


def test_crossover_and_mutation_probabilities(public_dir):
    algorithm = build(ga, "ref_week", public_dir, seed=2, max_generations=40)
    algorithm.run()
    pairs = algorithm.stats["crossovers"] + algorithm.stats["copies"]
    assert pairs == 200 and algorithm.stats["children"] == 400
    assert 0.60 < algorithm.stats["crossovers"] / pairs < 0.80                 # 70%
    assert 0.15 < algorithm.stats["mutated_children"] / 400 < 0.25             # 20%


# --------------------------------------------------------------------------- time, anytime and copies
@pytest.mark.parametrize("module", MODULES)
def test_time_budget_is_respected_on_the_largest_instance(module, public_dir):
    algorithm = build(module, "06", public_dir, deadline=1.0, seed=1)
    t = time.monotonic()
    algorithm.run()
    elapsed = time.monotonic() - t
    assert elapsed <= 1.0, elapsed
    assert algorithm.status == "ok"
    assert_valid(algorithm.get_best_solution(), load("06", public_dir))


@pytest.mark.parametrize("module", MODULES)
def test_no_time_means_an_explicit_status_and_an_empty_answer(module, public_dir):
    algorithm = build(module, "06", public_dir, deadline=0.0)
    algorithm.run()
    assert algorithm.status == "no_solution_in_time" and algorithm.get_best_solution() is None


@pytest.mark.parametrize("module", MODULES)
def test_best_solution_is_available_while_running_and_is_a_copy(module, public_dir):
    inst = load("01", public_dir)
    algorithm = build(module, "01", public_dir, deadline=2.5, seed=1)
    worker = threading.Thread(target=algorithm.run)
    worker.start()
    time.sleep(1.2)
    early = algorithm.get_best_solution()                      # anytime: valid before run() returns
    assert early, "no solution available after 1.2 s"
    assert_valid(early, inst)
    early_value = evaluate_schedule(early, inst).total_penalty
    early[0][0] = "CORRUPTED"                                  # callers cannot damage the stored best
    worker.join()
    final = algorithm.get_best_solution()
    assert_valid(final, inst)
    assert evaluate_schedule(final, inst).total_penalty <= early_value
    final[1][1] = "CORRUPTED"
    assert algorithm.get_best_solution()[1][1] != "CORRUPTED"


@pytest.mark.parametrize("module", MODULES)
@pytest.mark.parametrize("name", PUBLIC)
def test_final_answers_are_valid_tournament_format(module, name, public_dir):
    inst = load(name, public_dir)
    kw = {"max_iterations": 10} if module is rs else {"max_generations": 2}
    algorithm = build(module, name, public_dir, seed=0, **kw)
    algorithm.run()
    best = algorithm.get_best_solution()
    assert_valid(best, inst)
    assert evaluate_schedule(best, inst).total_penalty == algorithm.best_objective


# --------------------------------------------------------------------------- compatibility with tester.py
SUBMISSION_DIRS = [pytest.param("random_search", rs, id="random_search"), pytest.param("ga", ga, id="ga")]


@pytest.mark.parametrize("folder,module", SUBMISSION_DIRS)
def test_submission_folder_is_tester_ready(folder, module):
    """tester.py does `from metaheuristic import Metaheuristic`, so each folder holds metaheuristic.py + the tester."""
    import hashlib
    directory = SUBMISSIONS / folder
    assert (directory / "metaheuristic.py").is_file()
    assert hashlib.sha256((directory / "tester.py").read_bytes()).hexdigest() == TESTER_SHA256
    assert module.__file__ == str(directory / "metaheuristic.py")
    assert module.Metaheuristic.__name__ == "Metaheuristic"


def run_like_tester(module, deadline, path, **kwargs):
    """The exact calls of tester.py: Metaheuristic(deadline, instance) and func_timeout(deadline, met.run)."""
    func_timeout = pytest.importorskip("func_timeout")
    met = module.Metaheuristic(deadline, path, **kwargs)
    t1 = time.time()
    timed_out = False
    try:
        func_timeout.func_timeout(deadline, met.run)
        total_time = time.time() - t1
    except func_timeout.FunctionTimedOut:
        timed_out, total_time = True, deadline
    return met, total_time, timed_out


@pytest.mark.parametrize("folder,module", SUBMISSION_DIRS)
@pytest.mark.parametrize("name", ["01", "06"])
def test_runs_inside_func_timeout_and_finishes_before_the_deadline(folder, module, name, public_dir):
    met, total_time, timed_out = run_like_tester(module, 2, instance_path(name, public_dir), seed=1)
    assert not timed_out, "the algorithm must stop by itself before func_timeout has to kill it"
    assert total_time < 2.0, total_time
    assert met.status == "ok"
    assert_valid(met.get_best_solution(), load(name, public_dir))


@pytest.mark.parametrize("folder,module", SUBMISSION_DIRS)
def test_survives_being_killed_by_func_timeout(folder, module, public_dir):
    """A negative time_margin makes the algorithm ignore the deadline, so func_timeout interrupts run() at an
    arbitrary point. The best solution must still be valid, never worse than the recorded objective, and the
    killed computation must really stop."""
    inst = load("01", public_dir)
    met, total_time, timed_out = run_like_tester(module, 1, instance_path("01", public_dir), seed=2, time_margin=-100)
    assert timed_out and total_time == 1
    best = met.get_best_solution()
    assert_valid(best, inst)
    assert evaluate_schedule(best, inst).total_penalty <= met.best_objective
    work = (met.best_objective, getattr(met, "iterations", None), getattr(met, "generation", None), met.evaluations
            if hasattr(met, "evaluations") else None)
    time.sleep(0.6)                                            # a zombie thread would keep changing these
    assert work == (met.best_objective, getattr(met, "iterations", None), getattr(met, "generation", None),
                    met.evaluations if hasattr(met, "evaluations") else None)


@pytest.mark.parametrize("folder,module", SUBMISSION_DIRS)
def test_real_tester_py_runs_with_exit_code_zero(folder, module, public_dir):
    pytest.importorskip("click")
    pytest.importorskip("func_timeout")
    for flags in (["-d", "2", "-i"], ["--deadline", "2", "--instance"]):       # both spellings of the docstring
        started = time.time()
        done = subprocess.run([sys.executable, "tester.py", *flags, instance_path("07", public_dir)],
                              cwd=SUBMISSIONS / folder, capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr
        assert done.stderr == ""
        report = parse_tester_report(done.stdout)
        assert report["Factible"] == "True" and report["Motivo parada"] == "time_limit"
        assert report["Dimensiones"] == "%d enfermeros x %d días" % (len(load("07", public_dir)["nurses"]),
                                                                    load("07", public_dir)["number_of_days"])
        penalties = ast.literal_eval(report["Desglose"])
        assert float(report["Penalización"]) == sum(penalties.values())          # total = sum of the breakdown
        assert float(report["Tiempo total"].split("s")[0]) < 2.0
        assert time.time() - started < 4.0


def parse_tester_report(stdout):
    """tester.py prints 'Label:   value' lines."""
    report = {}
    for line in stdout.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            report[key.strip()] = value.strip()
    return report


# --------------------------------------------------------------------------- what the new tester calls after run()
@pytest.mark.parametrize("folder,module", SUBMISSION_DIRS)
def test_new_tester_failure_branch_for_an_infeasible_instance(folder, module):
    """No solution => get_best_solution() is None (the tester tests `is None`) and a reason is available."""
    pytest.importorskip("click")
    pytest.importorskip("func_timeout")
    done = subprocess.run([sys.executable, "tester.py", "-d", "2", "-i", str(FIXTURES / "infeasible_hall.json")],
                          cwd=SUBMISSIONS / folder, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and done.stderr == ""
    assert done.stdout.startswith("[FALLO]") and "motivo: infeasible_instance" in done.stdout


@pytest.mark.parametrize("module", MODULES)
def test_validate_schedule_method_matches_the_project_validator(module, public_dir):
    for name in ("hard_basic", "ref_week", "01", "06"):
        inst = load(name, public_dir)
        algorithm = build(module, name, public_dir)
        algorithm.read_problem_instance(algorithm.problem_path)
        rng = random.Random(5)
        model = algorithm.model
        grids = [model.random_schedule(rng) for _ in range(3)]                                   # feasible
        grids += [random_grid(rng, inst, p) for p in (0.1, 0.5, 0.9) for _ in range(6)]          # mostly infeasible
        for grid in grids:
            assert algorithm._validate_schedule(grid) is validate_schedule(grid, inst).feasible
        bad = [r[:] for r in grids[0]]
        for corrupt, expect_evaluator_error in (
            (lambda g: g.pop(), True),                                                           # missing nurse row
            (lambda g: g[0].pop(), True),                                                        # short row
            (lambda g: g[0].__setitem__(0, "NOPE"), True),                                       # unknown shift id
            (lambda g: g[0].__setitem__(0, "off"), True),                                        # OFF is case sensitive
            (lambda g: g[0].__setitem__(0, ["OFF"]), True),                                      # not a string
        ):
            broken = [r[:] for r in grids[0]]
            corrupt(broken)
            assert algorithm._validate_schedule(broken) is False                                 # False, never an exception
            if expect_evaluator_error:
                with pytest.raises((ValueError, TypeError)):
                    validate_schedule(broken, inst)
        assert algorithm._validate_schedule(None) is False


@pytest.mark.parametrize("module", MODULES)
def test_evaluate_schedule_method_matches_the_project_evaluator(module, public_dir):
    for name in ("ref_week", "01", "04", "06"):
        inst = load(name, public_dir)
        algorithm = build(module, name, public_dir)
        algorithm.read_problem_instance(algorithm.problem_path)
        rng = random.Random(9)
        grids = [algorithm.model.random_schedule(rng) for _ in range(3)]
        grids += [random_grid(rng, inst, p) for p in (0.2, 0.7) for _ in range(3)]               # infeasible ones too
        for grid in grids:
            total, penalties = algorithm._evaluate_schedule(grid)
            ref = evaluate_schedule(grid, inst)
            assert penalties == dict(ref.penalties)
            assert total == ref.total_penalty                                                     # inf when infeasible
            assert isinstance(total, float)


@pytest.mark.parametrize("module", MODULES)
def test_methods_work_without_a_previous_run(module, public_dir):
    algorithm = build(module, "ref_week", public_dir)                                             # model not loaded yet
    grid = [["OFF"] * 7 for _ in range(3)]
    assert algorithm._validate_schedule(grid) is False and algorithm._evaluate_schedule(grid)[0] == float("inf")


@pytest.mark.parametrize("module", MODULES)
def test_termination_reasons(module, public_dir):
    algorithm = build(module, "ref_week", public_dir, seed=1)
    assert algorithm.termination_reason == "not_run"
    capped = {"max_iterations": 5} if module is rs else {"max_generations": 3}
    algorithm = build(module, "ref_week", public_dir, seed=1, **capped)
    algorithm.run()
    assert algorithm.termination_reason == ("max_iterations" if module is rs else "max_generations")
    algorithm = build(module, "ref_week", public_dir, deadline=1, seed=1)
    algorithm.run()
    assert algorithm.termination_reason == "time_limit" and algorithm.status == "ok"
    algorithm = build(module, "ref_week", public_dir, deadline=0.0)
    algorithm.run()
    assert algorithm.termination_reason == "time_limit" and algorithm.get_best_solution() is None
    algorithm = build(module, "infeasible_hall", public_dir)
    algorithm.run()
    assert algorithm.termination_reason == "infeasible_instance" and algorithm.get_best_solution() is None


@pytest.mark.parametrize("folder,module", SUBMISSION_DIRS)
def test_interrupted_run_reports_external_timeout_and_the_tester_calls_still_work(folder, module, public_dir):
    inst = load("01", public_dir)
    met, total_time, timed_out = run_like_tester(module, 1, instance_path("01", public_dir), seed=4, time_margin=-100)
    assert timed_out and met.termination_reason == "external_timeout"
    best = met.get_best_solution()
    assert best is not None and met._validate_schedule(met.best_solution) is True      # exactly what tester.py does
    cost, penalties = met._evaluate_schedule(met.best_solution)
    ref = evaluate_schedule(best, inst)
    assert cost == ref.total_penalty and penalties == dict(ref.penalties)
