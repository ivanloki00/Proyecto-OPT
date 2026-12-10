from __future__ import annotations

import json
import random
import time
from typing import Any, Callable, Sequence


class Metaheuristic:
    """Interfaz única para el torneo: construcción inicial factible + descenso simple."""

    REQUIRED_KEYS = ("number_of_days", "skills", "shifts", "nurses")
    OFF = "OFF"

    def __init__(
        self,
        time_deadline: float,
        problem_path: str,
        seed: int | None = 0,
        swap_probability: float = 0.5,
        tolerance: float = 0.0,
        repair: bool = True,
        fill_to_demand: bool = True,
        use_augmenting: bool = True,
        randomize_initial: bool = False,
        max_iterations: int | None = None,
        stagnation_limit: int | None = None,
        safety_margin: float | None = None,
        **kwargs: Any,
    ):
        if not isinstance(time_deadline, (int, float)) or isinstance(time_deadline, bool) or time_deadline <= 0:
            raise ValueError(f"time_deadline must be a positive number, got {time_deadline!r}")
        if not 0.0 <= swap_probability <= 1.0:
            raise ValueError("swap_probability must be in [0, 1]")
        if tolerance < 0:
            raise ValueError("tolerance must be >= 0")
        for name, val in (("max_iterations", max_iterations), ("stagnation_limit", stagnation_limit)):
            if val is not None and (not isinstance(val, int) or val < 1):
                raise ValueError(f"{name} must be None or an integer >= 1")
        if safety_margin is not None and safety_margin < 0:
            raise ValueError("safety_margin must be None or >= 0")

        self.time_deadline = float(time_deadline)
        self.problem_path = problem_path
        self.seed = seed
        self.swap_probability = swap_probability
        self.tolerance = tolerance
        self.repair = repair
        self.fill_to_demand = fill_to_demand
        self.use_augmenting = use_augmenting
        self.randomize_initial = randomize_initial
        self.max_iterations = max_iterations
        self.stagnation_limit = stagnation_limit
        self.safety_margin = safety_margin

        # Atributos públicos esperados por la plantilla y tester.py
        self.best_solution: list[list[str]] | None = None
        self.termination_reason: str | None = None

        # Datos de la instancia (poblados en read_problem_instance)
        self._days: int = 0
        self._skills: list[str] = []
        self._n_shifts: int = 0
        self._shift_ids: list[str] = []
        self._needed: dict[str, str] = {}
        self._demand: list[list[int]] = []
        self._n_nurses: int = 0
        self._nurse_ids: list[int] = []
        self._nurse_skills: list[set[str]] = []
        self._min_assign: list[int] = []
        self._max_assign: list[int] = []
        self._min_consec: list[int] = []
        self._max_consec: list[int] = []
        self._min_free: list[int] = []
        self._max_free: list[int] = []
        self._complete_weekends: list[bool] = []
        self._same_shift_weekend: list[bool] = []
        self._unwanted_patterns: list[list[str]] = []
        self._days_off: list[set[int]] = []
        self._shift_off: list[set[tuple[int, str]]] = []

        # Estructuras derivadas para la búsqueda (pobladas en run)
        self._qualified: list[set[str]] = []
        self._options: list[list[str]] = []

    # ------------------------------------------------------------------
    # Métodos obligatorios de la plantilla y del tester
    # ------------------------------------------------------------------
    def read_problem_instance(self, problem_path: str) -> None:
        """Lee el JSON de la instancia, valida sus campos y guarda sus atributos."""
        with open(problem_path, encoding="utf-8") as handle:
            instance = json.load(handle)

        missing = [k for k in self.REQUIRED_KEYS if k not in instance]
        if missing:
            raise ValueError(f"Malformed instance, missing keys: {missing}")

        days = instance["number_of_days"]
        if not isinstance(days, int) or isinstance(days, bool) or days < 1:
            raise ValueError("number_of_days must be a positive integer")

        skills = instance["skills"]
        if not isinstance(skills, list):
            raise ValueError("instance.skills must be a list")

        shifts = instance["shifts"]
        if not isinstance(shifts, list) or not shifts:
            raise ValueError("instance.shifts must be a non-empty list")

        nurses = instance["nurses"]
        if not isinstance(nurses, list):
            raise ValueError("instance.nurses must be a list")

        self._days = days
        self._skills = list(skills)
        self._n_shifts = len(shifts)
        self._shift_ids = []
        self._needed = {}
        self._demand = []

        for shift in shifts:
            sid = shift.get("shift_id")
            if not isinstance(sid, str) or not sid or sid in self._needed:
                raise ValueError(f"Invalid or duplicate shift_id {sid!r}")
            req_skill = shift.get("needed_skill")
            if not isinstance(req_skill, str) or not req_skill:
                raise ValueError(f"Shift {sid!r} must have a valid needed_skill")
            shift_demand = shift.get("demand")
            if (
                not isinstance(shift_demand, list)
                or len(shift_demand) != days
                or any(not isinstance(d, int) or isinstance(d, bool) or d < 0 for d in shift_demand)
            ):
                raise ValueError(f"Demand for shift {sid!r} must contain {days} non-negative integers")
            self._shift_ids.append(sid)
            self._needed[sid] = req_skill
            self._demand.append(list(shift_demand))

        self._n_nurses = len(nurses)
        self._nurse_ids = []
        self._nurse_skills = []
        self._min_assign = []
        self._max_assign = []
        self._min_consec = []
        self._max_consec = []
        self._min_free = []
        self._max_free = []
        self._complete_weekends = []
        self._same_shift_weekend = []
        self._unwanted_patterns = []
        self._days_off = []
        self._shift_off = []

        for idx, nurse in enumerate(nurses):
            min_a = nurse.get("min_assignments")
            max_a = nurse.get("max_assignments")
            if not isinstance(min_a, int) or not isinstance(max_a, int) or min_a > max_a:
                raise ValueError(f"Invalid assignment bounds for nurse {idx}")

            min_c = nurse.get("min_consecutive_days")
            max_c = nurse.get("max_consecutive_days")
            if not isinstance(min_c, int) or not isinstance(max_c, int) or min_c > max_c:
                raise ValueError(f"Invalid working streak bounds for nurse {idx}")

            min_f = nurse.get("min_consecutive_free_days")
            max_f = nurse.get("max_consecutive_free_days")
            if not isinstance(min_f, int) or not isinstance(max_f, int) or min_f > max_f:
                raise ValueError(f"Invalid free streak bounds for nurse {idx}")

            patterns = nurse.get("unwanted_patterns", [])
            if any(not isinstance(p, str) or not p for p in patterns):
                raise ValueError(f"Invalid unwanted_patterns for nurse {idx}")

            self._nurse_ids.append(nurse.get("nurse_id", idx))
            self._nurse_skills.append(set(nurse.get("skills", [])))
            self._min_assign.append(min_a)
            self._max_assign.append(max_a)
            self._min_consec.append(min_c)
            self._max_consec.append(max_c)
            self._min_free.append(min_f)
            self._max_free.append(max_f)
            self._complete_weekends.append(bool(nurse.get("complete_weekends", False)))
            self._same_shift_weekend.append(bool(nurse.get("same_shift_weekend", False)))
            self._unwanted_patterns.append(list(patterns))
            self._days_off.append(set(nurse.get("days_off_requests", [])))
            self._shift_off.append({(r["day"], r["shift_type"]) for r in nurse.get("shift_off_requests", [])})

    def get_best_solution(self) -> list[list[str]] | None:
        """
        This method is used to return EXTERNALLY the best solution found so far in the metaheuristic. The solution should be returned in a very
        specific format. For that, you are addressed to the project specification. Please, bear in mind that, INTERNALLY, you can represent
        solutions in any format that you see fit. However, externally, solutions should always be returned in the same way in order to participate in the tournament.
        If you follow this template, self.best_solution should contain the best solution found so far and you should return that solution encoded in the specified format.
        If the returned solution does not follow the format specified in the project specification, you will be disqualified from the tournament.
        """
        if self.best_solution is None:
            return None
        return [list(row) for row in self.best_solution]

    def run(self) -> None:
        """Ejecuta lectura -> construcción factible -> búsqueda local bajo presupuesto."""
        # 1. Lectura de instancia
        self.read_problem_instance(self.problem_path)

        started = time.monotonic()
        budget = self.time_deadline
        margin = min(0.5, 0.05 * budget) if self.safety_margin is None else self.safety_margin
        hard = started + budget
        soft = started + max(0.0, budget - margin)
        hard_expired = lambda: time.monotonic() >= hard
        soft_expired = lambda: time.monotonic() >= soft

        self.best_solution = None
        self.termination_reason = "interrupted"
        
        if hard_expired():
            self.termination_reason = "deadline_before_construction"
            return

        self._qualified = [
            {sid for sid, skill in self._needed.items() if skill in self._nurse_skills[i]}
            for i in range(self._n_nurses)
        ]
        self._options = [
            [self.OFF] + [sid for sid in self._shift_ids if sid in self._qualified[i]]
            for i in range(self._n_nurses)
        ]
        rng = random.Random(self.seed)

        # 2. Construcción inicial factible
        init_schedule = self._construct_initial_schedule(
            seed=self.seed if self.randomize_initial else None,
            hard_expired=hard_expired,
            soft_expired=soft_expired,
        )
        if init_schedule is None:
            return

        self.best_solution = [list(row) for row in init_schedule]
        if soft_expired():
            self.termination_reason = "deadline"
            return

        # 3. Búsqueda local sobre vecindarios pequeños
        self._local_search(init_schedule, rng, soft_expired)

    # ------------------------------------------------------------------
    # Sección 1: Validador y Evaluador
    # ------------------------------------------------------------------
    def _validate_schedule(self, schedule: Sequence[Sequence[str]] | None) -> bool:
        """Comprueba dimensiones, turnos conocidos, habilidades y cobertura mínima."""
        if schedule is None or self._days <= 0 or len(schedule) != self._n_nurses:
            return False

        for n_idx, nurse_schedule in enumerate(schedule):
            if len(nurse_schedule) != self._days:
                return False
            skills = self._nurse_skills[n_idx]
            for shift_id in nurse_schedule:
                if shift_id == self.OFF:
                    continue
                req_skill = self._needed.get(shift_id)
                if req_skill is None or req_skill not in skills:
                    return False

        for day in range(self._days):
            for sid in self._shift_ids:
                req_skill = self._needed[sid]
                if not any(
                    schedule[n_idx][day] == sid and req_skill in self._nurse_skills[n_idx]
                    for n_idx in range(self._n_nurses)
                ):
                    return False

        return True

    def _evaluate_schedule(self, schedule: Sequence[Sequence[str]] | None) -> tuple[float, dict[str, int]]:
        """Calcula las nueve componentes blandas de penalización (sin revalidar)."""
        if schedule is None or self._days <= 0:
            return float("inf"), {}

        demand_pen = 0
        for day in range(self._days):
            counts = {sid: 0 for sid in self._shift_ids}
            for row in schedule:
                sid = row[day]
                if sid != self.OFF:
                    counts[sid] += 1
            for s_idx, sid in enumerate(self._shift_ids):
                demand_pen += abs(counts[sid] - self._demand[s_idx][day])

        penalties = {
            "demand": demand_pen,
            "assignments": 0,
            "working_streaks": 0,
            "free_streaks": 0,
            "complete_weekends": 0,
            "same_shift_weekends": 0,
            "unwanted_patterns": 0,
            "days_off": 0,
            "shift_off": 0,
        }

        weekends = [(d, d + 1) for d in range(5, self._days - 1, 7)]

        for n_idx in range(self._n_nurses):
            row = schedule[n_idx]
            working = [sid != self.OFF for sid in row]

            total_w = sum(working)
            penalties["assignments"] += (
                max(0, self._min_assign[n_idx] - total_w)
                + max(0, total_w - self._max_assign[n_idx])
            )

            penalties["working_streaks"] += self._streak_deviation(
                working, True, self._min_consec[n_idx], self._max_consec[n_idx]
            )
            penalties["free_streaks"] += self._streak_deviation(
                working, False, self._min_free[n_idx], self._max_free[n_idx]
            )

            if self._complete_weekends[n_idx]:
                penalties["complete_weekends"] += sum(
                    (row[sat] == self.OFF) != (row[sun] == self.OFF) for sat, sun in weekends
                )
            if self._same_shift_weekend[n_idx]:
                penalties["same_shift_weekends"] += sum(
                    row[sat] != self.OFF and row[sun] != self.OFF and row[sat] != row[sun]
                    for sat, sun in weekends
                )

            for pattern in self._unwanted_patterns[n_idx]:
                pat_shifts = pattern.split("-")
                length = len(pat_shifts)
                penalties["unwanted_patterns"] += sum(
                    list(row[start : start + length]) == pat_shifts
                    for start in range(self._days - length + 1)
                )

            penalties["days_off"] += sum(row[d] != self.OFF for d in self._days_off[n_idx])
            penalties["shift_off"] += sum(
                0 <= d < self._days and row[d] == shift_type
                for d, shift_type in self._shift_off[n_idx]
            )

        return float(sum(penalties.values())), penalties

    @staticmethod
    def _streak_deviation(values: Sequence[bool], target: bool, minimum: int, maximum: int) -> int:
        deviation = 0
        start = 0
        n = len(values)
        while start < n:
            end = start + 1
            while end < n and values[end] == values[start]:
                end += 1
            if values[start] is target:
                run_len = end - start
                deviation += max(0, minimum - run_len) + max(0, run_len - maximum)
            start = end
        return deviation

    # ------------------------------------------------------------------
    # Sección 2: Construcción inicial factible
    # ------------------------------------------------------------------
    def _construct_initial_schedule(
        self,
        *,
        seed: int | None,
        hard_expired: Callable[[], bool],
        soft_expired: Callable[[], bool],
    ) -> list[list[str]] | None:
        candidates = [
            [n for n in range(self._n_nurses) if self._shift_ids[s] in self._qualified[n]]
            for s in range(self._n_shifts)
        ]
        flexibility = [len(self._qualified[n]) for n in range(self._n_nurses)]
        order = sorted(range(self._n_shifts), key=lambda s: (len(candidates[s]), s))

        rng = random.Random(seed) if seed is not None else None
        schedule = [[self.OFF] * self._days for _ in range(self._n_nurses)]
        assigned = [0] * self._n_nurses
        count = [[0] * self._days for _ in range(self._n_shifts)]
        ranks: list[list[int]] = []

        def load(n: int) -> float:
            return assigned[n] / self._max_assign[n] if self._max_assign[n] else float("inf")

        # Fase 1: cobertura mínima obligatoria
        for day in range(self._days):
            if hard_expired():
                self.termination_reason = "init_timed_out"
                return None

            rank = list(range(self._n_nurses))
            if rng is not None:
                rng.shuffle(rank)
            ranks.append(rank)

            def sort_key(n: int, s: int) -> tuple[int, int, float, int]:
                req_off = day in self._days_off[n] or (day, self._shift_ids[s]) in self._shift_off[n]
                return (flexibility[n], int(req_off), load(n), rank[n])

            owner: dict[int, int] = {}

            def augment(shift: int, visited: set[int]) -> bool:
                for n in sorted(candidates[shift], key=lambda m: sort_key(m, shift)):
                    if n not in visited:
                        visited.add(n)
                        if n not in owner or augment(owner[n], visited):
                            owner[n] = shift
                            return True
                return False

            for shift in order:
                free = [n for n in candidates[shift] if n not in owner]
                if free:
                    owner[min(free, key=lambda n: sort_key(n, shift))] = shift
                elif not self.use_augmenting or not augment(shift, set()):
                    self.termination_reason = (
                        f"init_failed: no coverage for shift {self._shift_ids[shift]!r} on day {day}"
                    )
                    return None

            for nurse, shift in owner.items():
                schedule[nurse][day] = self._shift_ids[shift]
                assigned[nurse] += 1
                count[shift][day] += 1

        # Fase 2: relleno opcional hacia la demanda preferida
        if self.fill_to_demand:
            for day in range(self._days):
                if soft_expired():
                    break
                rank = ranks[day]
                for shift in order:
                    for _ in range(max(0, self._demand[shift][day] - count[shift][day])):
                        eligible = [
                            n for n in candidates[shift]
                            if schedule[n][day] == self.OFF
                            and assigned[n] < self._max_assign[n]
                            and day not in self._days_off[n]
                            and (day, self._shift_ids[shift]) not in self._shift_off[n]
                        ]
                        if not eligible:
                            break
                        nurse = min(eligible, key=lambda n: (flexibility[n], load(n), rank[n]))
                        schedule[nurse][day] = self._shift_ids[shift]
                        assigned[nurse] += 1
                        count[shift][day] += 1

        if not self._validate_schedule(schedule):
            self.termination_reason = "init_failed: rejected by independent validator"
            return None

        return schedule

    # ------------------------------------------------------------------
    # Sección 3: Vecindarios pequeños, reparación y descenso simple
    # ------------------------------------------------------------------
    def _sample_move(self, current: Sequence[Sequence[str]], rng: random.Random) -> tuple | None:
        if self._n_nurses >= 2 and rng.random() < self.swap_probability:
            a, b = rng.sample(range(self._n_nurses), 2)
            return ("swap", rng.randrange(self._days), a, b)
        n, d = rng.randrange(self._n_nurses), rng.randrange(self._days)
        choices = [v for v in self._options[n] if v != current[n][d]]
        return ("reassign", n, d, rng.choice(choices)) if choices else None

    def _apply_move(self, schedule: Sequence[Sequence[str]], move: tuple) -> list[list[str]] | None:
        if move[0] == "swap":
            _, d, a, b = move
            if not (0 <= a < self._n_nurses and 0 <= b < self._n_nurses and 0 <= d < self._days) or a == b:
                return None
            ca, cb = schedule[a][d], schedule[b][d]
            if ca == cb:
                return None
            if (cb != self.OFF and cb not in self._qualified[a]) or (ca != self.OFF and ca not in self._qualified[b]):
                return None
            candidate = [list(row) for row in schedule]
            candidate[a][d], candidate[b][d] = cb, ca
            return candidate

        _, n, d, val = move
        if not (0 <= n < self._n_nurses and 0 <= d < self._days):
            return None
        if val != self.OFF and val not in self._qualified[n]:
            return None
        old_val = schedule[n][d]
        if old_val == val:
            return None

        candidate = [list(row) for row in schedule]
        candidate[n][d] = val

        # Reparar solo si el turno abandonado quedó descubierto
        if old_val != self.OFF and not any(
            candidate[m][d] == old_val and old_val in self._qualified[m]
            for m in range(self._n_nurses)
        ):
            if not self.repair:
                return None
            reserves = [
                m for m in range(self._n_nurses)
                if m != n and candidate[m][d] == self.OFF and old_val in self._qualified[m]
            ]
            if not reserves:
                return None

            def rep_key(m: int) -> tuple[int, float, int]:
                req = d in self._days_off[m] or (d, old_val) in self._shift_off[m]
                worked = sum(c != self.OFF for c in candidate[m])
                cap = self._max_assign[m]
                load = worked / cap if cap else float("inf")
                return (int(req), load, m)

            candidate[min(reserves, key=rep_key)][d] = old_val
            if not self._validate_schedule(candidate):
                return None

        return candidate

    def _local_search(
        self,
        initial_schedule: list[list[str]],
        rng: random.Random,
        soft_expired: Callable[[], bool],
    ) -> None:
        current = initial_schedule
        best_penalty, _ = self._evaluate_schedule(current)
        iterations = 0
        last_improvement = 0

        while True:
            if best_penalty <= 0:
                self.termination_reason = "optimum_reached"
                return
            if self.max_iterations is not None and iterations >= self.max_iterations:
                self.termination_reason = "max_iterations"
                return
            if self.stagnation_limit is not None and iterations - last_improvement >= self.stagnation_limit:
                self.termination_reason = "stagnation"
                return
            if soft_expired():
                self.termination_reason = "deadline"
                return

            iterations += 1
            move = self._sample_move(current, rng)
            if move is None:
                continue
            candidate = self._apply_move(current, move)
            if candidate is None:
                continue

            penalty, _ = self._evaluate_schedule(candidate)
            if penalty < best_penalty:
                self.best_solution = [list(row) for row in candidate]
                best_penalty = penalty
                current = candidate
                last_improvement = iterations
            elif penalty <= best_penalty + self.tolerance:
                current = candidate