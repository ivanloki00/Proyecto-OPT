"""Baseline 2 - genetic algorithm (tournament-compliant ``Metaheuristic`` class, single self-contained file).

Internal representation = tournament format (list of lists of strings, one row per nurse).

    initial population  30 random feasible individuals (same procedure as the random-search baseline)
    each generation     binary tournament -> 10 parents -> 5 pairs
                        pair: with probability 0.7 one-point crossover at one nurse's schedule (both children),
                              otherwise both parents are copied
                        every child (copied or crossed): with probability 0.2 mutation, which changes each gene
                              (nurse-day cell) with probability 0.05
                        every child is then FIXED (``_Model.fix``): unqualified cells removed, all shifts covered
                              (feasibility) and the preferred number of nurses restored when possible
    survivors           the best 30 of population + children (elitist truncation)

Interpretation choices (the statement leaves them open):
  * One-point crossover over the row-major genome: pick nurse i and a cut day c (1..N-1); child 1 takes the
    rows of parent 1 before i, row i = parent 1 up to c + parent 2 from c, the rows of parent 2 after i;
    child 2 is the mirror image.
  * Mutation replaces a gene by a different value among OFF and the shifts the nurse is qualified for.
  * Tournament: two distinct random individuals, the lower objective wins (ties: the first drawn).
Instances where some shift can never be covered are reported (``self.status``), never faked.
"""
# ===== BEGIN SHARED CORE (identical in both baseline files; a test checks it) =====
import json
import random
import time

OFF = "OFF"


class _Model:
    """Problem data, the standard objective and the feasibility 'fix' (no search happens here).

    Solutions use the tournament format everywhere: ``schedule[nurse][day]`` is a shift id or ``"OFF"``.

    Feasibility (hard constraints) = every shift is covered every day by >= 1 nurse holding its skill, and
    nurses only work shifts they are qualified for. One cell per nurse and day gives "one shift per day".
    The fix procedure (``fix``) works day by day, so it only needs the per-day shift -> nurse matching.
    """

    def __init__(self, instance):
        if not isinstance(instance, dict):
            raise ValueError("The problem instance must contain a JSON object")
        self.n_days = N = instance["number_of_days"]
        nurses, shifts = instance["nurses"], instance["shifts"]
        self.n_nurses = P = len(nurses)
        self.n_shifts = S = len(shifts)
        self.shift_ids = [s["shift_id"] for s in shifts]
        self.shift_index = {sid: i for i, sid in enumerate(self.shift_ids)}
        self.demand = [list(s["demand"]) for s in shifts]
        needed = [s["needed_skill"] for s in shifts]
        skills = [set(n.get("skills", [])) for n in nurses]
        self.can = [{sid for sid, need in zip(self.shift_ids, needed) if need in sk} for sk in skills]
        self.qual = [[n for n in range(P) if self.shift_ids[s] in self.can[n]] for s in range(S)]
        self.order = list(range(S))          # shifts are processed in input order (the order does not change the result)
        self.options = [[OFF] + sorted(c) for c in self.can]                    # valid cell values per nurse
        self.weekends = [(d, d + 1) for d in range(5, N - 1, 7)]                # day 0 is a Monday
        self.contract = [
            (n.get("min_assignments", 0), n.get("max_assignments", N),
             n.get("min_consecutive_days", 1), n.get("max_consecutive_days", N),
             n.get("min_consecutive_free_days", 1), n.get("max_consecutive_free_days", N),
             bool(n.get("complete_weekends")), bool(n.get("same_shift_weekend")),
             [p.split("-") for p in n.get("unwanted_patterns", [])],
             list(n.get("days_off_requests", [])),
             [(r["day"], r["shift_type"]) for r in n.get("shift_off_requests", [])])
            for n in nurses
        ]

    # ------------------------------------------------------------------ standard objective
    @staticmethod
    def _streaks(flags, lo, hi):
        """Penalty of every maximal run of True: shortfall below lo plus excess above hi (edge runs count)."""
        total, run = 0, 0
        for f in flags + [False]:
            if f:
                run += 1
            elif run:
                total += max(0, lo - run) + max(0, run - hi)
                run = 0
        return total

    def breakdown(self, schedule):
        """The nine penalty components of the project statement (same rules as schedule_evaluator)."""
        N = self.n_days
        pen = dict(demand=0, assignments=0, working_streaks=0, free_streaks=0, complete_weekends=0,
                   same_shift_weekends=0, unwanted_patterns=0, days_off=0, shift_off=0)
        count = [[0] * N for _ in range(self.n_shifts)]
        for row in schedule:
            for d, cell in enumerate(row):
                if cell != OFF:
                    count[self.shift_index[cell]][d] += 1
        pen["demand"] = sum(abs(count[s][d] - self.demand[s][d])
                            for s in range(self.n_shifts) for d in range(N))
        for n, row in enumerate(schedule):
            lo_a, hi_a, lo_w, hi_w, lo_f, hi_f, complete, same, patterns, days_off, shifts_off = self.contract[n]
            working = [cell != OFF for cell in row]
            worked = sum(working)
            pen["assignments"] += max(0, lo_a - worked) + max(0, worked - hi_a)
            pen["working_streaks"] += self._streaks(working, lo_w, hi_w)
            pen["free_streaks"] += self._streaks([not w for w in working], lo_f, hi_f)
            for sat, sun in self.weekends:
                if complete and working[sat] != working[sun]:
                    pen["complete_weekends"] += 1
                if same and working[sat] and working[sun] and row[sat] != row[sun]:
                    pen["same_shift_weekends"] += 1
            for pattern in patterns:
                length = len(pattern)
                pen["unwanted_patterns"] += sum(row[s:s + length] == pattern for s in range(N - length + 1))
            pen["days_off"] += sum(working[d] for d in days_off if 0 <= d < N)
            pen["shift_off"] += sum(0 <= d < N and row[d] == sid for d, sid in shifts_off)
        return pen

    def total(self, schedule):
        return sum(self.breakdown(schedule).values())

    def is_feasible(self, schedule):
        """Hard constraints only: dimensions, known shift ids, qualification and coverage. Never raises."""
        try:
            if len(schedule) != self.n_nurses:
                return False
            covered = [[False] * self.n_days for _ in range(self.n_shifts)]
            for n, row in enumerate(schedule):
                if len(row) != self.n_days:
                    return False
                for d, cell in enumerate(row):
                    if cell == OFF:
                        continue
                    if not isinstance(cell, str) or cell not in self.can[n]:      # unknown shift or unqualified
                        return False
                    covered[self.shift_index[cell]][d] = True
            return all(all(flags) for flags in covered)
        except TypeError:
            return False

    # ------------------------------------------------------------------ feasibility fix
    def random_schedule(self, rng):
        """Random feasible schedule aiming at the preferred demand: fix() applied to an empty schedule.
        Returns None only if the instance itself is infeasible."""
        schedule = [[OFF] * self.n_days for _ in range(self.n_nurses)]
        return schedule if self.fix(schedule, rng) else None

    def fix(self, schedule, rng):
        """Repair ``schedule`` in place; True on success, False if some shift can never be covered.

        Per day:  (1) unqualified assignments -> OFF;  (2) shifts above max(demand, 1) lose random nurses;
        (3) every uncovered shift gets a qualified nurse;  (4) shifts below max(demand, 1) gain nurses while
        possible. Steps 3 and 4 use ``_acquire``: a free qualified nurse if there is one, otherwise a chain
        of reassignments (augmenting path), so a shortfall is left only when no assignment can remove it."""
        for d in range(self.n_days):
            if not self._fix_day(schedule, d, rng):
                return False
        return True

    def _fix_day(self, schedule, d, rng):
        ids, can, qual = self.shift_ids, self.can, self.qual
        for n in range(self.n_nurses):
            cell = schedule[n][d]
            if cell != OFF and cell not in can[n]:
                schedule[n][d] = OFF
        count = dict.fromkeys(ids, 0)
        for n in range(self.n_nurses):
            if schedule[n][d] != OFF:
                count[schedule[n][d]] += 1
        target = {sid: max(self.demand[s][d], 1) for s, sid in enumerate(ids)}

        for s in self.order:                                             # (2) remove surplus
            sid = ids[s]
            extra = count[sid] - target[sid]
            if extra > 0:
                holders = [n for n in qual[s] if schedule[n][d] == sid]
                for n in rng.sample(holders, extra):
                    schedule[n][d] = OFF
                count[sid] = target[sid]

        def acquire(s, visited):
            """Give shift s one more nurse, without uncovering or shrinking any other shift."""
            sid = ids[s]
            free = [n for n in qual[s] if schedule[n][d] == OFF]
            if free:
                schedule[rng.choice(free)][d] = sid
                count[sid] += 1
                return True
            busy = [n for n in qual[s] if n not in visited]
            rng.shuffle(busy)
            for n in busy:
                visited.add(n)
                current = schedule[n][d]
                if current != sid and acquire(self.shift_index[current], visited):
                    schedule[n][d] = sid                                  # n is replaced on its old shift
                    count[current] -= 1
                    count[sid] += 1
                    return True
            return False

        for s in self.order:                                             # (3) coverage
            if count[ids[s]] == 0 and not acquire(s, set()):
                return False
        for s in self.order:                                             # (4) preferred demand
            while count[ids[s]] < target[ids[s]] and acquire(s, set()):
                pass
        return True
# ===== END SHARED CORE =====


class Metaheuristic:
    """Genetic algorithm baseline. HEADERS of the template methods are unchanged."""

    def read_problem_instance(self, problem_path):
        """Reads the JSON instance and prepares the data structures. No search happens here."""
        with open(problem_path, encoding="utf-8") as instance_file:
            instance = json.load(instance_file)
        self.instance = instance
        self.model = _Model(instance)

    def get_best_solution(self):
        """Returns an independent copy of the best schedule found so far (tournament format), or None if none."""
        best = self.best_solution
        if best is None:
            return None
        return [row[:] for row in best]

    def _model(self):
        if self.model is None:
            self.read_problem_instance(self.problem_path)
        return self.model

    def _validate_schedule(self, schedule):
        """True iff ``schedule`` satisfies the hard constraints (dimensions, shift ids, skills, coverage)."""
        return self._model().is_feasible(schedule)

    def _evaluate_schedule(self, schedule):
        """Returns (total_cost, penalties): the standard objective and its nine-component breakdown.
        The total is infinite for an infeasible schedule, like schedule_evaluator.evaluate_schedule."""
        model = self._model()
        try:
            penalties = model.breakdown(schedule)
        except (KeyError, IndexError, TypeError):
            penalties = {}
        total = float(sum(penalties.values())) if penalties and model.is_feasible(schedule) else float("inf")
        return total, penalties

    def run(self):
        self._started = time.monotonic()               # tester.py counts the deadline from the start of run()
        self.termination_reason = "external_timeout"   # stays so only if func_timeout interrupts run()
        self.read_problem_instance(self.problem_path) #You should keep this line. Otherwise, disqualified from the tournament
        rng = random.Random(self.seed)
        model = self.model
        self.population = []
        reason = None
        while len(self.population) < self.population_size:                            # initial population
            if not self._time_left():
                reason = "time_limit"
                break
            schedule = model.random_schedule(rng)
            if schedule is None:                       # some shift can never be covered: no feasible schedule exists
                self.status = "infeasible_instance"
                self.termination_reason = "infeasible_instance"
                return
            self.population.append((self._consider(schedule), schedule))
        while reason is None:
            if self.max_generations is not None and self.generation >= self.max_generations:
                reason = "max_generations"
            elif not self._time_left():
                reason = "time_limit"
            else:
                children = self._make_children(rng)
                if self.status == "infeasible_instance":
                    reason = "infeasible_instance"
                    break
                self.population = sorted(self.population + children, key=lambda ind: ind[0])[:self.population_size]
                self.generation += 1
        self.termination_reason = reason
        if self.status != "infeasible_instance":
            self.status = "ok" if self.best_solution is not None else "no_solution_in_time"

    def __init__(self, time_deadline, problem_path, seed=None, population_size=30, num_parents=10,
                 crossover_prob=0.7, mutation_prob=0.2, gene_mutation_prob=0.05, max_generations=None,
                 time_margin=0.5, **kwargs):
        """
        Args:
            time_deadline: computation limit in seconds (measured from the start of run()).
            problem_path: path of the JSON instance.
            seed: seed of the random generator (None -> non-reproducible).
            population_size: individuals kept per generation (30 in the baseline).
            num_parents: parents chosen by binary tournament per generation (10; must be even).
            crossover_prob: probability that a pair of parents is crossed (0.7).
            mutation_prob: probability that a child (copied or crossed) is mutated (0.2).
            gene_mutation_prob: probability that each gene of a mutated child changes (0.05).
            max_generations: optional cap (used for reproducible experiments/tests).
            time_margin: seconds kept free before the deadline (capped at 5% of the budget).
            kwargs: ignored, so the tournament can pass extra keys.
        """
        if num_parents < 2 or num_parents % 2:
            raise ValueError("num_parents must be an even number >= 2")
        if population_size < 2:
            raise ValueError("population_size must be >= 2")
        self.problem_path = problem_path
        self.best_solution = None
        self.time_deadline = time_deadline
        self.seed = seed
        self.population_size = population_size
        self.num_parents = num_parents
        self.crossover_prob = crossover_prob
        self.mutation_prob = mutation_prob
        self.gene_mutation_prob = gene_mutation_prob
        self.max_generations = max_generations
        self.time_margin = time_margin
        self.best_objective = float("inf")
        self.generation = 0                            # completed generations
        self.evaluations = 0
        self.history = []                              # (elapsed seconds, objective) at every new best
        self.stats = {"crossovers": 0, "copies": 0, "mutated_children": 0, "children": 0}
        self.population = []                           # list of (objective, schedule), best first after a generation
        self.status = "not_run"                        # ok | infeasible_instance | no_solution_in_time
        self.termination_reason = "not_run"            # time_limit | max_iterations/max_generations | infeasible_instance | external_timeout
        self.model = None
        self._started = None

    # ------------------------------------------------------------------ genetic operators
    @staticmethod
    def _tournament(population, rng):
        """Binary tournament: two distinct random individuals, the lower objective wins (ties: first drawn)."""
        a, b = rng.sample(range(len(population)), 2)
        return population[a] if population[a][0] <= population[b][0] else population[b]

    @staticmethod
    def _crossover(parent1, parent2, rng):
        """One-point crossover at one nurse's schedule (cut after day c of nurse i). Returns two new children."""
        nurse = rng.randrange(len(parent1))
        days = len(parent1[0])
        cut = rng.randrange(1, days) if days > 1 else 0
        child1 = ([r[:] for r in parent1[:nurse]] + [parent1[nurse][:cut] + parent2[nurse][cut:]]
                  + [r[:] for r in parent2[nurse + 1:]])
        child2 = ([r[:] for r in parent2[:nurse]] + [parent2[nurse][:cut] + parent1[nurse][cut:]]
                  + [r[:] for r in parent1[nurse + 1:]])
        return child1, child2

    def _mutate(self, child, rng):
        """Each gene changes with probability gene_mutation_prob to another value valid for that nurse."""
        for nurse, row in enumerate(child):
            options = self.model.options[nurse]
            if len(options) < 2:
                continue
            for day in range(len(row)):
                if rng.random() < self.gene_mutation_prob:
                    row[day] = rng.choice([o for o in options if o != row[day]])

    def _make_children(self, rng):
        """One generation of offspring: tournament selection, crossover/copy, mutation, fix, evaluation."""
        parents = [self._tournament(self.population, rng) for _ in range(self.num_parents)]
        raw = []
        for i in range(0, self.num_parents, 2):
            first, second = parents[i][1], parents[i + 1][1]
            if rng.random() < self.crossover_prob:
                raw.extend(self._crossover(first, second, rng))
                self.stats["crossovers"] += 1
            else:
                raw.append([r[:] for r in first])
                raw.append([r[:] for r in second])
                self.stats["copies"] += 1
        children = []
        for child in raw:
            if not self._time_left():                  # keep what is already evaluated, stop producing
                break
            if rng.random() < self.mutation_prob:
                self._mutate(child, rng)
                self.stats["mutated_children"] += 1
            if not self.model.fix(child, rng):         # cannot happen once the initial population exists
                self.status = "infeasible_instance"
                break
            self.stats["children"] += 1
            children.append((self._consider(child), child))
        return children

    # ------------------------------------------------------------------ helpers
    def _time_left(self):
        if self._started is None:
            self._started = time.monotonic()
        margin = min(self.time_margin, 0.05 * self.time_deadline)
        return time.monotonic() < self._started + self.time_deadline - margin

    def _consider(self, schedule):
        """Evaluates a feasible schedule, updates the best-so-far and returns its objective."""
        value = self.model.total(schedule)
        self.evaluations += 1
        if value < self.best_objective:
            self.best_solution = [row[:] for row in schedule]      # replaced, never mutated in place
            self.best_objective = value                            # (solution first: safe if run() is interrupted)
            self.history.append((time.monotonic() - self._started, value))
        return value


if __name__ == "__main__":
    import sys
    algorithm = Metaheuristic(float(sys.argv[2]) if len(sys.argv) > 2 else 10.0, sys.argv[1],
                              seed=int(sys.argv[3]) if len(sys.argv) > 3 else None)
    algorithm.run()
    print(algorithm.status, algorithm.best_objective, "generations:", algorithm.generation)
