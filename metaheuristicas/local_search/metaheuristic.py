"""Metaheurística para el Nurse Rostering Problem (NRP): construcción factible + búsqueda local.

QUÉ HACE (método Metaheuristic.run)
  1. Lee y valida la instancia (JSON).
  2. Construye un horario FACTIBLE: cubre cada (día, turno) con un profesional cualificado y,
     si fill_to_demand, añade personal hacia la demanda preferida.
  3. Lo mejora con una búsqueda local de un movimiento por iteración (swap o reassign) hasta que
     se cumple una condición de parada. Devuelve el mejor horario encontrado.
  No es un algoritmo genético, ni VNS, ni búsqueda tabú, y no garantiza el óptimo global.

CONCEPTOS
  - Horario: lista de filas (una por profesional, en el orden del JSON); cada fila tiene un valor
    por día: el id de un turno o "OFF" (día libre). Una celda solo guarda un valor, así que
    "un turno por profesional y día" se cumple siempre.
  - Reglas DURAS (factibilidad): cada día, cada turno tiene al menos un profesional cualificado
    (con la habilidad que pide el turno), aunque su demanda sea 0.
  - Reglas BLANDAS (coste): nueve penalizaciones sin pesos (demand, assignments, working_streaks,
    free_streaks, complete_weekends, same_shift_weekends, unwanted_patterns, days_off, shift_off).
    El coste de un horario es su suma; se busca minimizarlo.

ESTRUCTURA DEL FICHERO (todo dentro de la clase Metaheuristic)
  - Métodos de la plantilla del curso: __init__, read_problem_instance, get_best_solution, run.
  - Sección 1: _validate_schedule (reglas duras) y _evaluate_schedule (las nueve penalizaciones).
  - Sección 2: _construct_initial_schedule (cobertura obligatoria + relleno).
  - Sección 3: _sample_move, _apply_move (con reparación) y _local_search (el bucle de búsqueda).

TIEMPO
  hard = inicio + time_deadline;  soft = hard - margen (por defecto min(0.5 s, 5 % del presupuesto)).
  La cobertura obligatoria solo se aborta en hard (un horario factible vale más que el margen);
  el relleno y la búsqueda paran en soft. La lectura de la instancia ocurre ANTES de arrancar el
  reloj, así que su duración no se descuenta de time_deadline.

ACEPTACIÓN DE VECINOS (B = mejor coste visto hasta ahora)
  coste < B                   -> nuevo mejor y nuevo estado actual
  B <= coste <= B + tolerance -> solo nuevo estado actual (el mejor no cambia)
  en otro caso                -> se descarta
  Se compara con el MEJOR coste, no con el coste del estado actual.

termination_reason (por qué terminó run)
  optimum_reached, max_iterations, stagnation, deadline  -> fin de la búsqueda (hay solución)
  init_failed: ..., init_timed_out, deadline_before_construction -> no hay solución (None)
  interrupted -> valor inicial; es el que queda si algo corta run antes de terminar
"""
from __future__ import annotations

import json
import random
import time
from typing import Any, Callable, Sequence


class Metaheuristic:
    """Interfaz única para el torneo: construcción inicial factible + descenso simple."""

    # Claves que debe tener el JSON de la instancia (se comprueban en read_problem_instance).
    REQUIRED_KEYS = ("number_of_days", "skills", "shifts", "nurses")
    # Valor externo de una celda sin turno (día libre).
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
        """Configura el algoritmo. No lee la instancia ni calcula nada.

        Obligatorios (los pasa el torneo / tester.py):
            time_deadline: presupuesto de tiempo de run(), en segundos.
            problem_path: ruta del JSON de la instancia.

        Opcionales (valor por defecto entre paréntesis):
            seed (0): semilla del generador aleatorio de la búsqueda; misma semilla => mismos movimientos.
            swap_probability (0.5): probabilidad de elegir un swap en lugar de un reassign.
            tolerance (0.0): un candidato que no mejora el mejor pero cuesta <= mejor + tolerance
                pasa a ser el estado actual (sin sustituir al mejor).
            repair (True): repara la cobertura que pierde un reassign; si es False, esos movimientos se rechazan.
            fill_to_demand (True): tras la cobertura obligatoria, añade personal hacia la demanda preferida.
            use_augmenting (True): si un turno se queda sin candidato libre, intenta recolocar con un camino aumentante.
            randomize_initial (False): la construcción inicial desempata al azar con la semilla (si no, es determinista).
            max_iterations (None): límite de iteraciones de la búsqueda.
            stagnation_limit (None): para si pasan tantas iteraciones sin mejorar el mejor coste.
            safety_margin (None): segundos antes del plazo duro en que paran el relleno y la búsqueda;
                None = min(0.5 s, 5 % del presupuesto).
            **kwargs: se aceptan (la plantilla lo exige) pero se ignoran.
        """
        # --- Validación de parámetros: se falla enseguida con ValueError si algo no es válido ---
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

        # --- Guardado de parámetros (el plazo se convierte a float) ---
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
        # best_solution: mejor horario factible encontrado hasta ahora (lista de filas) o None si aún no hay.
        # termination_reason: por qué terminó run() (lista en la cabecera del módulo).
        self.best_solution: list[list[str]] | None = None
        self.termination_reason: str | None = None

        # Datos de la instancia (poblados en read_problem_instance)
        # Convención: las listas '_xxx' por profesional están indexadas por la posición del profesional en el
        # JSON (0..n_nurses-1); los turnos se identifican por su id (cadena) o por su posición en _shift_ids.
        # _demand[s][d] = demanda preferida del turno s el día d; _days_off[n] = días que n pidió libres;
        # _shift_off[n] = pares (día, turno) que n pidió no trabajar.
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
        # _qualified[n] = ids de turno para los que el profesional n tiene la habilidad necesaria.
        # _options[n] = valores que puede tomar una celda de n: "OFF" + sus turnos cualificados.
        self._qualified: list[set[str]] = []
        self._options: list[list[str]] = []

    # ------------------------------------------------------------------
    # Métodos obligatorios de la plantilla y del tester
    # ------------------------------------------------------------------
    def read_problem_instance(self, problem_path: str) -> None:
        """Lee el JSON de la instancia, valida sus campos y guarda sus atributos."""
        # 1) Lectura del JSON.
        with open(problem_path, encoding="utf-8") as handle:
            instance = json.load(handle)

        # 2) Comprobación de claves obligatorias.
        missing = [k for k in self.REQUIRED_KEYS if k not in instance]
        if missing:
            raise ValueError(f"Malformed instance, missing keys: {missing}")

        # 3) Validación de los campos de nivel superior (tipos y rangos).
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

        # 4) Datos globales. Las listas se reinician, de modo que se puede volver a leer otra instancia.
        self._days = days
        self._skills = list(skills)
        self._n_shifts = len(shifts)
        self._shift_ids = []
        self._needed = {}
        self._demand = []

        # 5) Turnos. El índice de un turno es su posición en la lista; el id (shift_id) debe ser una
        # cadena no vacía y única, y 'demand' debe tener un entero >= 0 por cada día.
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

        # 6) Profesionales: se rellenan listas paralelas (la misma posición = el mismo profesional).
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
            # Límites del total de días trabajados (min <= max).
            min_a = nurse.get("min_assignments")
            max_a = nurse.get("max_assignments")
            if not isinstance(min_a, int) or not isinstance(max_a, int) or min_a > max_a:
                raise ValueError(f"Invalid assignment bounds for nurse {idx}")

            # Límites de la racha de días consecutivos TRABAJADOS.
            min_c = nurse.get("min_consecutive_days")
            max_c = nurse.get("max_consecutive_days")
            if not isinstance(min_c, int) or not isinstance(max_c, int) or min_c > max_c:
                raise ValueError(f"Invalid working streak bounds for nurse {idx}")

            # Límites de la racha de días consecutivos LIBRES.
            min_f = nurse.get("min_consecutive_free_days")
            max_f = nurse.get("max_consecutive_free_days")
            if not isinstance(min_f, int) or not isinstance(max_f, int) or min_f > max_f:
                raise ValueError(f"Invalid free streak bounds for nurse {idx}")

            # Patrones no deseados: cadenas de ids de turno separados por '-' (por ejemplo "E-L-E").
            patterns = nurse.get("unwanted_patterns", [])
            if any(not isinstance(p, str) or not p for p in patterns):
                raise ValueError(f"Invalid unwanted_patterns for nurse {idx}")

            # Se guardan los datos del profesional. Las peticiones se guardan como CONJUNTOS (búsqueda rápida).
            # OJO: si una petición está repetida, el conjunto la cuenta una vez; el evaluador del equipo
            # (schedule_evaluator.py) la cuenta dos. En las instancias públicas no hay peticiones repetidas.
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

    # Devuelve una COPIA del mejor horario (la lista interna no se expone), o None si aún no hay ninguno.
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

        # Plazos. El reloj arranca DESPUÉS de leer la instancia: el tiempo de lectura no cuenta en time_deadline.
        #   hard   = límite estricto (inicio + time_deadline).
        #   soft   = hard - margen. El relleno y la búsqueda paran aquí; el margen cubre la última iteración y
        #            el retorno. Margen por defecto: min(0.5 s, 5 % del presupuesto), o safety_margin si se indica.
        started = time.monotonic()
        budget = self.time_deadline
        margin = min(0.5, 0.05 * budget) if self.safety_margin is None else self.safety_margin
        hard = started + budget
        soft = started + max(0.0, budget - margin)
        # Funciones sin argumentos que consultan el reloj; se pasan a las fases para que comprueben el plazo.
        hard_expired = lambda: time.monotonic() >= hard
        soft_expired = lambda: time.monotonic() >= soft

        # Estado inicial de esta ejecución: sin solución y motivo 'interrupted' (es el que queda si algo
        # corta run antes de que termine).
        self.best_solution = None
        self.termination_reason = "interrupted"
        
        # Salvaguarda: con el reloj recién arrancado, solo saltaría con un presupuesto prácticamente nulo.
        # En ese caso no se construye nada y best_solution queda en None.
        if hard_expired():
            self.termination_reason = "deadline_before_construction"
            return

        # Datos derivados para la construcción y la búsqueda (ya dentro del presupuesto de tiempo).
        self._qualified = [
            {sid for sid, skill in self._needed.items() if skill in self._nurse_skills[i]}
            for i in range(self._n_nurses)
        ]
        self._options = [
            [self.OFF] + [sid for sid in self._shift_ids if sid in self._qualified[i]]
            for i in range(self._n_nurses)
        ]
        # Generador aleatorio de la búsqueda: con semilla fija, los movimientos muestreados son reproducibles.
        rng = random.Random(self.seed)

        # 2. Construcción inicial factible
        init_schedule = self._construct_initial_schedule(
            seed=self.seed if self.randomize_initial else None,
            hard_expired=hard_expired,
            soft_expired=soft_expired,
        )
        # Sin horario factible (instancia imposible o plazo duro vencido): termination_reason ya dice por qué
        # y best_solution sigue en None.
        if init_schedule is None:
            return

        # El horario inicial ya es factible (lo validó la construcción): se publica como mejor solución desde
        # ya, para que get_best_solution() tenga respuesta aunque algo corte la ejecución después.
        self.best_solution = [list(row) for row in init_schedule]
        # Si el plazo blando ya venció al terminar de construir, se devuelve el horario inicial sin buscar.
        if soft_expired():
            self.termination_reason = "deadline"
            return

        # 3. Búsqueda local sobre vecindarios pequeños
        # _local_search actualiza best_solution cuando mejora y fija termination_reason al terminar.
        self._local_search(init_schedule, rng, soft_expired)

    # ------------------------------------------------------------------
    # Sección 1: Validador y Evaluador
    # ------------------------------------------------------------------
    def _validate_schedule(self, schedule: Sequence[Sequence[str]] | None) -> bool:
        """Comprueba dimensiones, turnos conocidos, habilidades y cobertura mínima."""
        # Forma básica: hay una fila por profesional.
        if schedule is None or self._days <= 0 or len(schedule) != self._n_nurses:
            return False

        # Regla 1: cada fila tiene un valor por día y cada turno asignado existe y es compatible con las
        # habilidades del profesional. ('Un turno por profesional y día' queda garantizado: una celda = un valor.)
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

        # Regla 2 (cobertura): cada día, cada turno tiene al menos un profesional cualificado asignado,
        # aunque su demanda sea 0.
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

        # 1) demand: suma de |asignados - demanda preferida| por (día, turno). Penaliza quedarse corto y pasarse.
        demand_pen = 0
        for day in range(self._days):
            counts = {sid: 0 for sid in self._shift_ids}
            for row in schedule:
                sid = row[day]
                if sid != self.OFF:
                    counts[sid] += 1
            for s_idx, sid in enumerate(self._shift_ids):
                demand_pen += abs(counts[sid] - self._demand[s_idx][day])

        # Desglose de las nueve penalizaciones; el coste total es su suma (sin pesos).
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

        # Pares (sábado, domingo): el día 0 es lunes, así que los sábados son los días 5, 12, 19...
        # Solo cuentan los fines de semana completos dentro del horizonte.
        weekends = [(d, d + 1) for d in range(5, self._days - 1, 7)]

        # Penalizaciones individuales de cada profesional.
        for n_idx in range(self._n_nurses):
            row = schedule[n_idx]
            # working[d] = True si el profesional trabaja ese día (con cualquier turno).
            working = [sid != self.OFF for sid in row]

            # 2) assignments: desviación del total de días trabajados respecto a [min_assignments, max_assignments].
            total_w = sum(working)
            penalties["assignments"] += (
                max(0, self._min_assign[n_idx] - total_w)
                + max(0, total_w - self._max_assign[n_idx])
            )

            # 3) working_streaks y 4) free_streaks: cada racha de días trabajados (y cada racha de días libres) se
            # compara con su [mínimo, máximo]. Las rachas en los bordes del horizonte también cuentan.
            penalties["working_streaks"] += self._streak_deviation(
                working, True, self._min_consec[n_idx], self._max_consec[n_idx]
            )
            penalties["free_streaks"] += self._streak_deviation(
                working, False, self._min_free[n_idx], self._max_free[n_idx]
            )

            # 5) complete_weekends: penaliza trabajar solo uno de los dos días de un fin de semana.
            if self._complete_weekends[n_idx]:
                penalties["complete_weekends"] += sum(
                    (row[sat] == self.OFF) != (row[sun] == self.OFF) for sat, sun in weekends
                )
            # 6) same_shift_weekends: penaliza trabajar ambos días del fin de semana con turnos distintos.
            if self._same_shift_weekend[n_idx]:
                penalties["same_shift_weekends"] += sum(
                    row[sat] != self.OFF and row[sun] != self.OFF and row[sat] != row[sun]
                    for sat, sun in weekends
                )

            # 7) unwanted_patterns: cuenta todas las apariciones (también las solapadas) de la secuencia de turnos.
            for pattern in self._unwanted_patterns[n_idx]:
                pat_shifts = pattern.split("-")
                length = len(pat_shifts)
                penalties["unwanted_patterns"] += sum(
                    list(row[start : start + length]) == pat_shifts
                    for start in range(self._days - length + 1)
                )

            # 8) days_off: 1 por cada día pedido libre en el que se le asigna algún turno (se asume 0 <= d < días).
            penalties["days_off"] += sum(row[d] != self.OFF for d in self._days_off[n_idx])
            # 9) shift_off: 1 por cada petición (día, turno) en la que se le asigna justo ese turno;
            # los días fuera del horizonte se ignoran.
            penalties["shift_off"] += sum(
                0 <= d < self._days and row[d] == shift_type
                for d, shift_type in self._shift_off[n_idx]
            )

        # Coste total = suma de las nueve componentes; se devuelve también el desglose.
        return float(sum(penalties.values())), penalties

    @staticmethod
    def _streak_deviation(values: Sequence[bool], target: bool, minimum: int, maximum: int) -> int:
        """Suma la desviación de las rachas de `target` respecto a [minimum, maximum].

        Recorre `values` agrupando rachas de valores iguales. Solo cuentan las rachas del tipo pedido
        (True = días trabajados, False = días libres); cada una aporta su déficit (si es más corta que
        `minimum`) más su exceso (si es más larga que `maximum`).
        Ejemplo: values=[T, T, F, T], target=True, minimum=2, maximum=3 -> rachas TT (2: bien) y T (1: déficit 1) -> 1.
        """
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
        """Construye un horario FACTIBLE o devuelve None si no puede.

        Fase 1 (obligatoria): cubre cada (día, turno) con un profesional cualificado distinto.
        Fase 2 (opcional, fill_to_demand): añade profesionales hacia la demanda preferida.
        Al final se comprueba el resultado con _validate_schedule.

        Argumentos:
            seed: semilla para desempatar al azar (None = desempate determinista por índice de profesional).
            hard_expired: función sin argumentos; True si venció el plazo duro (aborta la fase 1).
            soft_expired: función sin argumentos; True si venció el plazo blando (detiene el relleno).
        Devuelve el horario (una fila por profesional) o None. Con None, self.termination_reason explica
        el motivo: 'init_timed_out' o 'init_failed: ...'.
        """
        # candidates[s] = índices de los profesionales cualificados para el turno s.
        candidates = [
            [n for n in range(self._n_nurses) if self._shift_ids[s] in self._qualified[n]]
            for s in range(self._n_shifts)
        ]
        # flexibility[n] = nº de turnos para los que n está cualificado (menos = más especialista).
        flexibility = [len(self._qualified[n]) for n in range(self._n_nurses)]
        # Orden de cobertura: primero los turnos con MENOS candidatos (los más escasos), para no gastar antes
        # a quienes hacen falta después. En caso de empate, el que aparece antes en el JSON.
        order = sorted(range(self._n_shifts), key=lambda s: (len(candidates[s]), s))

        # Solo hay azar si se pasó una semilla (randomize_initial); si no, la construcción es determinista.
        rng = random.Random(seed) if seed is not None else None
        # schedule[n][d]: turno del profesional n el día d (todo OFF al principio).
        # assigned[n]: días que lleva trabajados n.   count[s][d]: nº de profesionales en el turno s el día d.
        # ranks[d]: orden de desempate de cada profesional ese día (se reutiliza en el relleno).
        schedule = [[self.OFF] * self._days for _ in range(self._n_nurses)]
        assigned = [0] * self._n_nurses
        count = [[0] * self._days for _ in range(self._n_shifts)]
        ranks: list[list[int]] = []

        # Carga normalizada = asignaciones / máximo contractual: reparte el trabajo en proporción a cada contrato.
        # Con max_assignments = 0 devuelve infinito (se evita asignarle trabajo).
        def load(n: int) -> float:
            return assigned[n] / self._max_assign[n] if self._max_assign[n] else float("inf")

        # Fase 1: cobertura mínima obligatoria
        # Cada día se resuelve por separado: las reglas duras no enlazan días distintos, así que 'cubrir todos
        # los turnos con profesionales distintos' es un emparejamiento independiente por día.
        for day in range(self._days):
            # Plazo duro: si vence aquí todavía no hay horario factible, así que se aborta sin solución.
            if hard_expired():
                self.termination_reason = "init_timed_out"
                return None

            # rank[n] = prioridad de desempate de n este día: el índice (o una permutación aleatoria si hay semilla).
            rank = list(range(self._n_nurses))
            if rng is not None:
                rng.shuffle(rank)
            ranks.append(rank)

            # Criterio para elegir profesional (menor es mejor), por este orden:
            #   1) flexibilidad (los especialistas primero, los flexibles quedan para turnos posteriores),
            #   2) evitar a quien pidió ese día/turno libre (aquí solo desempata: puede incumplirse),
            #   3) menor carga normalizada,  4) rank.
            def sort_key(n: int, s: int) -> tuple[int, int, float, int]:
                req_off = day in self._days_off[n] or (day, self._shift_ids[s]) in self._shift_off[n]
                return (flexibility[n], int(req_off), load(n), rank[n])

            # owner[n] = turno que se le asigna HOY al profesional n. Una vez en owner, n no puede tomar otro turno
            # el mismo día (garantiza un turno por profesional y día).
            owner: dict[int, int] = {}

            # Camino aumentante (como en un emparejamiento bipartito): intenta conseguir un profesional para `shift`
            # recolocando, de forma recursiva, a otro ya asignado a un turno diferente para el que también esté
            # cualificado. `visited` evita repetir profesionales y entrar en ciclos.
            def augment(shift: int, visited: set[int]) -> bool:
                for n in sorted(candidates[shift], key=lambda m: sort_key(m, shift)):
                    if n not in visited:
                        visited.add(n)
                        if n not in owner or augment(owner[n], visited):
                            owner[n] = shift
                            return True
                return False

            # Se atiende cada turno por orden de escasez.
            for shift in order:
                # Primero se busca un profesional cualificado que siga libre hoy.
                free = [n for n in candidates[shift] if n not in owner]
                if free:
                    owner[min(free, key=lambda n: sort_key(n, shift))] = shift
                # Si no queda ninguno, se intenta recolocar con el camino aumentante. Si tampoco es posible (o está
                # desactivado), ese turno no se puede cubrir: la instancia es infactible y se aborta sin solución.
                elif not self.use_augmenting or not augment(shift, set()):
                    self.termination_reason = (
                        f"init_failed: no coverage for shift {self._shift_ids[shift]!r} on day {day}"
                    )
                    return None

            # Se vuelca el reparto de hoy en el horario.
            for nurse, shift in owner.items():
                schedule[nurse][day] = self._shift_ids[shift]
                assigned[nurse] += 1
                count[shift][day] += 1

        # Fase 2: relleno opcional hacia la demanda preferida
        # Esta fase solo mejora la calidad del punto de partida: no puede romper la factibilidad. A diferencia de la
        # fase 1, aquí 'libre hoy', 'por debajo de max_assignments' y 'sin petición de libre' son FILTROS ESTRICTOS.
        # Si no hay elegibles, la demanda de ese turno queda sin cubrir (es un objetivo blando).
        if self.fill_to_demand:
            for day in range(self._days):
                # Plazo blando: se deja de rellenar y se conserva lo construido (sigue siendo factible).
                if soft_expired():
                    break
                rank = ranks[day]
                for shift in order:
                    # Faltan (demanda - ya asignados) profesionales en este turno y día.
                    for _ in range(max(0, self._demand[shift][day] - count[shift][day])):
                        # Elegibles: cualificados, libres hoy, por debajo de su máximo de asignaciones y sin petición de libre
                        # para ese día ni para ese turno.
                        eligible = [
                            n for n in candidates[shift]
                            if schedule[n][day] == self.OFF
                            and assigned[n] < self._max_assign[n]
                            and day not in self._days_off[n]
                            and (day, self._shift_ids[shift]) not in self._shift_off[n]
                        ]
                        if not eligible:
                            break
                        # Se elige el de menor flexibilidad y, a igualdad, el de menor carga.
                        nurse = min(eligible, key=lambda n: (flexibility[n], load(n), rank[n]))
                        schedule[nurse][day] = self._shift_ids[shift]
                        assigned[nurse] += 1
                        count[shift][day] += 1

        # Comprobación independiente de la construcción: dimensiones, turnos/habilidades y cobertura.
        if not self._validate_schedule(schedule):
            self.termination_reason = "init_failed: rejected by independent validator"
            return None

        return schedule

    # ------------------------------------------------------------------
    # Sección 3: Vecindarios pequeños, reparación y descenso simple
    # ------------------------------------------------------------------
    def _sample_move(self, current: Sequence[Sequence[str]], rng: random.Random) -> tuple | None:
        """Elige UN movimiento al azar con el generador `rng`.

        Devuelve ('swap', día, a, b) o ('reassign', n, d, valor), o None si no hay ninguna alternativa.
        """
        # Con probabilidad swap_probability: intercambio de dos profesionales en un día (requiere >= 2).
        if self._n_nurses >= 2 and rng.random() < self.swap_probability:
            a, b = rng.sample(range(self._n_nurses), 2)
            return ("swap", rng.randrange(self._days), a, b)
        # Si no: reasignación de una celda (profesional n, día d) a otro valor permitido.
        n, d = rng.randrange(self._n_nurses), rng.randrange(self._days)
        # Valores permitidos distintos del actual: OFF y los turnos para los que n está cualificado.
        choices = [v for v in self._options[n] if v != current[n][d]]
        # Sin alternativas (p. ej. alguien sin habilidades que ya está en OFF) no hay movimiento: se devuelve None.
        return ("reassign", n, d, rng.choice(choices)) if choices else None

    def _apply_move(self, schedule: Sequence[Sequence[str]], move: tuple) -> list[list[str]] | None:
        """Construye el horario vecino resultante de `move`, o devuelve None si se rechaza.

        Nunca modifica `schedule`: trabaja sobre una copia. Un candidato devuelto es siempre FACTIBLE.
        Se rechaza si: los índices no son válidos, el movimiento no cambia nada, alguien no está cualificado
        para lo que recibe, o (en un reassign) deja un turno sin cubrir y no se puede reparar.
        """
        # --- SWAP: dos profesionales intercambian lo que hacen el día d ---
        if move[0] == "swap":
            # Precondición: índices válidos y a != b.
            _, d, a, b = move
            if not (0 <= a < self._n_nurses and 0 <= b < self._n_nurses and 0 <= d < self._days) or a == b:
                return None
            # ca / cb = lo que hacen hoy a y b.
            ca, cb = schedule[a][d], schedule[b][d]
            # Mismo valor: el movimiento no cambiaría nada.
            if ca == cb:
                return None
            # Cada uno debe estar cualificado para lo que recibe (OFF siempre es válido).
            if (cb != self.OFF and cb not in self._qualified[a]) or (ca != self.OFF and ca not in self._qualified[b]):
                return None
            # Copia por filas: el horario original no se toca.
            candidate = [list(row) for row in schedule]
            candidate[a][d], candidate[b][d] = cb, ca
            # Un swap conserva cuántas personas hay en cada turno y día: la cobertura no cambia y no hay que reparar.
            return candidate

        # --- REASSIGN: la celda (n, d) pasa a valer `val` (un turno u OFF) ---
        _, n, d, val = move
        # Precondiciones: índices válidos, profesional cualificado para `val` y que la celda realmente cambie.
        if not (0 <= n < self._n_nurses and 0 <= d < self._days):
            return None
        if val != self.OFF and val not in self._qualified[n]:
            return None
        old_val = schedule[n][d]
        if old_val == val:
            return None

        # Copia y aplicación del cambio.
        candidate = [list(row) for row in schedule]
        candidate[n][d] = val

        # Reparar solo si el turno abandonado quedó descubierto
        # Si n era el único profesional cualificado en `old_val` ese día, el turno queda sin cubrir (viola una
        # regla dura). Si sigue cubierto (o la celda estaba en OFF), el candidato ya es factible: no hace falta
        # reparar ni revalidar.
        if old_val != self.OFF and not any(
            candidate[m][d] == old_val and old_val in self._qualified[m]
            for m in range(self._n_nurses)
        ):
            # Con repair=False, el movimiento se rechaza.
            if not self.repair:
                return None
            # Reservas: otros profesionales que hoy están libres (OFF) y cualificados para el turno abandonado.
            reserves = [
                m for m in range(self._n_nurses)
                if m != n and candidate[m][d] == self.OFF and old_val in self._qualified[m]
            ]
            # Sin reservas el movimiento no es reparable: se rechaza.
            if not reserves:
                return None

            # Elección de la reserva (menor es mejor): 1) que no haya pedido libre ese día/turno,
            # 2) menor carga (días trabajados / máximo), 3) menor índice.
            def rep_key(m: int) -> tuple[int, float, int]:
                req = d in self._days_off[m] or (d, old_val) in self._shift_off[m]
                worked = sum(c != self.OFF for c in candidate[m])
                cap = self._max_assign[m]
                load = worked / cap if cap else float("inf")
                return (int(req), load, m)

            # La reserva elegida cubre el turno que abandonó n.
            candidate[min(reserves, key=rep_key)][d] = old_val
            # Tras reparar se revalida el horario completo (red de seguridad).
            if not self._validate_schedule(candidate):
                return None

        # Candidato factible (con o sin reparación).
        return candidate

    def _local_search(
        self,
        initial_schedule: list[list[str]],
        rng: random.Random,
        soft_expired: Callable[[], bool],
    ) -> None:
        """Descenso simple desde `initial_schedule` hasta que se cumple una condición de parada.

        Va actualizando self.best_solution (solo cuando mejora ESTRICTAMENTE el mejor coste) y fija
        self.termination_reason al terminar. La factibilidad del mejor horario no se revalida al final:
        descansa en que _apply_move solo devuelve candidatos factibles.
        """
        # current = horario sobre el que se generan vecinos. best_penalty = mejor coste visto (el mejor
        # horario en sí está en self.best_solution).
        current = initial_schedule
        best_penalty, _ = self._evaluate_schedule(current)
        # iterations cuenta intentos (incluidos los movimientos descartados).
        # last_improvement = iteración de la última mejora del mejor (sirve para detectar estancamiento).
        iterations = 0
        last_improvement = 0

        # Bucle principal. Las paradas se comprueban ANTES de cada iteración, en este orden.
        while True:
            # Coste 0: no puede haber nada mejor (las penalizaciones no son negativas).
            if best_penalty <= 0:
                self.termination_reason = "optimum_reached"
                return
            # Límite de iteraciones (opcional; con él, una misma semilla da siempre el mismo resultado).
            if self.max_iterations is not None and iterations >= self.max_iterations:
                self.termination_reason = "max_iterations"
                return
            # Estancamiento: demasiadas iteraciones sin mejorar el mejor coste (opcional).
            if self.stagnation_limit is not None and iterations - last_improvement >= self.stagnation_limit:
                self.termination_reason = "stagnation"
                return
            # Plazo blando: se para con margen suficiente para devolver el resultado.
            if soft_expired():
                self.termination_reason = "deadline"
                return

            # Una iteración = un movimiento candidato.
            iterations += 1
            # 1) Muestrear un movimiento al azar.
            move = self._sample_move(current, rng)
            if move is None:
                continue
            # 2) Aplicarlo. None = rechazado (precondición incumplida o cobertura no reparable).
            candidate = self._apply_move(current, move)
            if candidate is None:
                continue

            # 3) Evaluar el candidato (las nueve penalizaciones). Se asume factible: ya lo garantiza _apply_move.
            penalty, _ = self._evaluate_schedule(candidate)
            # 4) Aceptación. Se compara con el MEJOR coste (no con el del estado actual).
            if penalty < best_penalty:
                # Mejora estricta: nuevo mejor (copia independiente) y nuevo estado actual.
                self.best_solution = [list(row) for row in candidate]
                best_penalty = penalty
                current = candidate
                last_improvement = iterations
            # No mejora el mejor, pero está dentro de la tolerancia (con tolerance=0: empata con el mejor):
            # pasa a ser el estado actual y best_solution no cambia.
            elif penalty <= best_penalty + self.tolerance:
                current = candidate
            # En cualquier otro caso el candidato se descarta y se pasa a la siguiente iteración.
