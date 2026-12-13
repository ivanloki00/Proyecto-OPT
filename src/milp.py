"""Modelo MILP de asignación de turnos con OR-Tools.

Interfaz de la plantilla del torneo: MILP(time_deadline, problem_path, solver_type="CBC"),
run() y get_best_solution() (lista de listas de cadenas, "OFF" = libre). CBC es el
valor por defecto porque fue el mejor solver en el benchmark de 120 s.

El archivo funciona solo: si schedule_evaluator.py está al lado se usa para informar
del coste exacto del horario; si no, se informa del valor objetivo del solver.
CBC y SCIP no escriben nada a disco. HiGHS solo se usa en los
experimentos de selección de solver (experiments_milp.py): OR-Tools ignora su límite
de tiempo con Solve(), así que se le pasa por proto y sus soluciones mejoradas se
leen de un archivo temporal.
"""

import json
import tempfile
import time
from pathlib import Path

from ortools.linear_solver import linear_solver_pb2, pywraplp

try:  # Solo para informar del coste; las decisiones las toma el modelo.
    from schedule_evaluator import evaluate_schedule
except ImportError:  # milp.py entregado sin el evaluador
    evaluate_schedule = None

OFF = "OFF"


def weekend_pairs(number_of_days):
    """Pares (sábado, domingo); el horizonte empieza en lunes (día 0)."""
    return [(day, day + 1) for day in range(5, number_of_days - 1, 7)]


class MILP:
    """Construye y resuelve el modelo con la interfaz del torneo."""

    # Por defecto CBC: el mejor solver en el benchmark de 120 s (experiments_milp.py).
    def __init__(self, time_deadline, problem_path, solver_type="CBC", *,
                 absolute_deadline=None, **kwargs):
        self.problem_path = problem_path
        self.time_deadline = time_deadline
        self.absolute_deadline = absolute_deadline
        self.solver_type = solver_type
        self.best_solution = None
        self.objective_value = None

    # 1. Datos de la instancia e índices del modelo.
    def read_problem_instance(self, problem_path):
        with open(problem_path, encoding="utf-8") as instance_file:
            instance = json.load(instance_file)

        if not isinstance(instance, dict):
            raise ValueError("The problem instance must contain a JSON object")

        self.instance = instance
        self.number_of_days = instance["number_of_days"]
        self.shifts = instance["shifts"]
        self.nurses = instance["nurses"]
        self.shift_by_id = {shift["shift_id"]: shift for shift in self.shifts}

        self.variables = {}
        self.demand_deviations = {}
        self.assignment_deviations = {}
        self.streak_terms = {"working_streaks": [], "free_streaks": []}
        self.weekend_terms = {"complete_weekends": [], "same_shift_weekends": []}
        self.preference_terms = {"unwanted_patterns": [], "days_off": [], "shift_off": []}

    def _build_model(self, deadline):
        """Genera el modelo por etapas como en el ejercicio de compras del Lab 3."""
        # 2. Creación del solver.
        solver = pywraplp.Solver.CreateSolver(self.solver_type)
        if solver is None:
            raise RuntimeError(f"Unable to create solver {self.solver_type!r}")
        solver.SetNumThreads(1)

        # 3. Variables de decisión.
        if time.monotonic() >= deadline:
            return None
        self._create_decision_variables(solver)

        # 4. Restricciones duras y linealización de penalizaciones.
        for add_constraints in (
            self._add_uniqueness_constraints,
            self._add_coverage_constraints,
            self._add_demand_deviation_variables,
            self._add_assignment_deviation_variables,
            self._add_streak_penalty_variables,
            self._add_weekend_penalty_terms,
            self._add_preference_terms,
        ):
            if time.monotonic() >= deadline:
                return None
            add_constraints(solver)

        # 5. Función objetivo.
        if time.monotonic() >= deadline:
            return None
        self._set_objective(solver)
        return solver

    def _create_decision_variables(self, solver):
        # x[n, d, s] vale 1 si el enfermero n trabaja el turno s el día d.
        for nurse_index, nurse in enumerate(self.nurses):
            skills = set(nurse["skills"])
            for day in range(self.number_of_days):
                for shift in self.shifts:
                    if shift["needed_skill"] in skills:
                        shift_id = shift["shift_id"]
                        self.variables[nurse_index, day, shift_id] = solver.BoolVar(
                            f"work_{nurse_index}_{day}_{shift_id}"
                        )

    def _add_uniqueness_constraints(self, solver):
        # H1. Para cada enfermero y día, sum_s x[n, d, s] <= 1.
        for nurse_index in range(len(self.nurses)):
            for day in range(self.number_of_days):
                uniqueness = solver.Constraint(0, 1, f"H1_uniqueness_{nurse_index}_{day}")
                for shift in self.shifts:
                    variable = self.variables.get((nurse_index, day, shift["shift_id"]))
                    if variable is not None:
                        uniqueness.SetCoefficient(variable, 1)

    def _add_coverage_constraints(self, solver):
        # H2. Para cada día y turno, sum_n x[n, d, s] >= 1 entre los cualificados.
        for day in range(self.number_of_days):
            for shift in self.shifts:
                shift_id = shift["shift_id"]
                coverage = solver.Constraint(1, solver.infinity(), f"H2_coverage_{day}_{shift_id}")
                for nurse_index in range(len(self.nurses)):
                    variable = self.variables.get((nurse_index, day, shift_id))
                    if variable is not None:
                        coverage.SetCoefficient(variable, 1)

    def _add_demand_deviation_variables(self, solver):
        # S1. La desviación domina cobertura - demanda y demanda - cobertura.
        for day in range(self.number_of_days):
            for shift in self.shifts:
                shift_id = shift["shift_id"]
                preferred = shift["demand"][day]
                deviation = solver.NumVar(0, solver.infinity(), f"demand_deviation_{day}_{shift_id}")
                self.demand_deviations[day, shift_id] = deviation

                excess = solver.Constraint(
                    -solver.infinity(), preferred, f"S1_demand_excess_{day}_{shift_id}"
                )
                shortage = solver.Constraint(
                    -solver.infinity(), -preferred, f"S1_demand_shortage_{day}_{shift_id}"
                )
                excess.SetCoefficient(deviation, -1)
                shortage.SetCoefficient(deviation, -1)
                for nurse_index in range(len(self.nurses)):
                    variable = self.variables.get((nurse_index, day, shift_id))
                    if variable is not None:
                        excess.SetCoefficient(variable, 1)
                        shortage.SetCoefficient(variable, -1)

    def _add_assignment_deviation_variables(self, solver):
        # S2. Una sola desviación cubre el déficit o el exceso de asignaciones.
        for nurse_index, nurse in enumerate(self.nurses):
            deviation = solver.NumVar(0, solver.infinity(), f"assignment_deviation_{nurse_index}")
            self.assignment_deviations[nurse_index] = deviation

            minimum = solver.Constraint(
                nurse["min_assignments"], solver.infinity(), f"S2_assignments_min_{nurse_index}"
            )
            maximum = solver.Constraint(
                -solver.infinity(), nurse["max_assignments"], f"S2_assignments_max_{nurse_index}"
            )
            minimum.SetCoefficient(deviation, 1)
            maximum.SetCoefficient(deviation, -1)
            for day in range(self.number_of_days):
                for shift in self.shifts:
                    variable = self.variables.get((nurse_index, day, shift["shift_id"]))
                    if variable is not None:
                        minimum.SetCoefficient(variable, 1)
                        maximum.SetCoefficient(variable, 1)

    def _working_days(self, solver, nurse_index, nurse):
        skills = set(nurse["skills"])
        eligible_shifts = [
            shift["shift_id"] for shift in self.shifts
            if shift["needed_skill"] in skills
        ]
        return [
            solver.Sum(self.variables[nurse_index, day, shift] for shift in eligible_shifts)
            for day in range(self.number_of_days)
        ]

    def _add_streak_penalty_variables(self, solver):
        """S3 y S4. Modela las rachas sobre días trabajados y su complemento."""
        for nurse_index, nurse in enumerate(self.nurses):
            working = self._working_days(solver, nurse_index, nurse)
            self._add_streak_terms(
                solver, nurse_index, "working_streaks", working,
                nurse["min_consecutive_days"], nurse["max_consecutive_days"],
            )
            self._add_streak_terms(
                solver, nurse_index, "free_streaks", [1 - day for day in working],
                nurse["min_consecutive_free_days"], nurse["max_consecutive_free_days"],
            )

    def _add_streak_terms(self, solver, nurse_index, family, active, minimum, maximum):
        """Cuenta déficits por racha exacta y excesos por ventana solapada."""
        if not active:
            return
        if not isinstance(minimum, int) or not isinstance(maximum, int):
            raise ValueError("Streak ranges must contain integer minimum and maximum values")
        if minimum > maximum:
            raise ValueError("Streak minimum cannot exceed maximum")

        terms = self.streak_terms[family]
        days = len(active)
        prefix = f"{family}_{nurse_index}"
        for length in range(1, min(minimum, days + 1)):
            for start in range(days - length + 1):
                stop = start + length
                literals = active[start:stop]
                if start > 0:
                    literals.append(1 - active[start - 1])
                if stop < days:
                    literals.append(1 - active[stop])
                short = self._all_match_indicator(solver, literals, f"{prefix}_short_{start}_{length}")
                terms.append((short, minimum - length))

        # Una racha de L días contiene max(0, L − máximo) ventanas completas.
        width = max(0, maximum) + 1
        for start in range(days - width + 1):
            excess = self._all_match_indicator(
                solver, active[start:start + width], f"{prefix}_excess_{start}",
            )
            terms.append((excess, 1))

        # Si el máximo es negativo, las ventanas de un día cuentan L.
        # El evaluador suma además -máximo una vez por cada inicio de racha.
        if maximum < 0:
            for start, day in enumerate(active):
                literals = [day] if start == 0 else [day, 1 - active[start - 1]]
                beginning = self._all_match_indicator(solver, literals, f"{prefix}_start_{start}")
                terms.append((beginning, -maximum))

    def _add_weekend_penalty_terms(self, solver):
        """S5 y S6. Añade una unidad por incumplimiento en cada par sábado-domingo."""
        for nurse_index, nurse in enumerate(self.nurses):
            complete_weekends = bool(nurse.get("complete_weekends"))
            same_shift_weekend = bool(nurse.get("same_shift_weekend"))
            if not complete_weekends and not same_shift_weekend:
                continue

            working = self._working_days(solver, nurse_index, nurse)
            eligible = [
                shift["shift_id"] for shift in self.shifts
                if shift["needed_skill"] in nurse["skills"]
            ]
            for weekend_index, (saturday, sunday) in enumerate(
                weekend_pairs(self.number_of_days)
            ):
                if complete_weekends:
                    penalty = solver.NumVar(0, 1, f"complete_weekend_{nurse_index}_{weekend_index}")
                    difference = working[saturday] - working[sunday]
                    solver.Add(penalty >= difference)
                    solver.Add(penalty >= -difference)
                    self.weekend_terms["complete_weekends"].append(penalty)

                if same_shift_weekend and len(eligible) >= 2:
                    mismatch = solver.NumVar(0, 1, f"same_shift_weekend_{nurse_index}_{weekend_index}")
                    for shift_id in eligible:
                        saturday_shift = self.variables[nurse_index, saturday, shift_id]
                        sunday_shift = self.variables[nurse_index, sunday, shift_id]
                        # Vale 1 si trabaja este turno el sábado y otro el domingo.
                        solver.Add(mismatch >= saturday_shift + working[sunday] - sunday_shift - 1)
                    # Minimizar el objetivo deja mismatch en cero en los demás casos.
                    self.weekend_terms["same_shift_weekends"].append(mismatch)

    def _add_preference_terms(self, solver):
        """S7, S8 y S9. Cuenta patrones y peticiones incumplidas."""
        days = range(self.number_of_days)
        for nurse_index, nurse in enumerate(self.nurses):
            patterns = nurse.get("unwanted_patterns", [])
            days_off = nurse.get("days_off_requests", [])
            shifts_off = nurse.get("shift_off_requests", [])
            if not (patterns or days_off or shifts_off):
                continue

            working = self._working_days(solver, nurse_index, nurse)
            self._add_pattern_terms(solver, nurse_index, working, patterns)

            # La indexación de S8 coincide con la de la fila en el evaluador.
            # Admite negativos representables y lanza IndexError fuera de ella.
            self.preference_terms["days_off"].extend(working[day] for day in days_off)

            for request in shifts_off:
                day = request["day"]
                if 0 <= day < self.number_of_days:
                    day = days[day]
                    term = self._shift_match(nurse_index, day, request["shift_type"], working)
                    if term is not None:
                        self.preference_terms["shift_off"].append(term)

    def _add_pattern_terms(self, solver, nurse_index, working, patterns):
        for pattern_index, pattern in enumerate(patterns):
            if not isinstance(pattern, str) or not pattern:
                raise ValueError("Unwanted patterns must be non-empty strings")
            shifts = pattern.split("-")
            for start in range(self.number_of_days - len(shifts) + 1):
                literals = [
                    self._shift_match(nurse_index, start + offset, shift, working)
                    for offset, shift in enumerate(shifts)
                ]
                if any(literal is None for literal in literals):
                    continue
                name = f"pattern_{nurse_index}_{pattern_index}_{start}"
                indicator = self._all_match_indicator(solver, literals, name)
                self.preference_terms["unwanted_patterns"].append(indicator)

    def _shift_match(self, nurse_index, day, shift, working):
        """Devuelve el indicador de un turno, de OFF o None si es imposible."""
        if shift == OFF:
            return 1 - working[day]
        if isinstance(shift, str):
            return self.variables.get((nurse_index, day, shift))
        return None

    @staticmethod
    def _all_match_indicator(solver, literals, name):
        """Devuelve 1 exactamente cuando todas las expresiones binarias valen 1."""
        indicator = solver.NumVar(0, 1, name)
        total = solver.Sum(literals)
        solver.Add(indicator >= total - len(literals) + 1, f"{name}_lower")
        for index, literal in enumerate(literals):
            solver.Add(indicator <= literal, f"{name}_upper_{index}")
        return indicator

    def _set_objective(self, solver):
        # Cada familia del evaluador aporta una unidad por desviación u ocurrencia.
        demand = solver.Sum(self.demand_deviations.values())  # S1
        assignments = solver.Sum(self.assignment_deviations.values())  # S2
        working_streaks = solver.Sum(
            indicator * weight for indicator, weight in self.streak_terms["working_streaks"]
        )  # S3
        free_streaks = solver.Sum(
            indicator * weight for indicator, weight in self.streak_terms["free_streaks"]
        )  # S4
        complete_weekends = solver.Sum(self.weekend_terms["complete_weekends"])  # S5
        same_shift_weekends = solver.Sum(self.weekend_terms["same_shift_weekends"])  # S6
        patterns = solver.Sum(self.preference_terms["unwanted_patterns"])  # S7
        days_off = solver.Sum(self.preference_terms["days_off"])  # S8
        shift_off = solver.Sum(self.preference_terms["shift_off"])  # S9

        # La suma combina los coeficientes cuando una variable aparece varias veces.
        solver.Minimize(solver.Sum((
            demand, assignments, working_streaks, free_streaks, complete_weekends,
            same_shift_weekends, patterns, days_off, shift_off,
        )))

    def _keep_if_better(self, schedule, solver_objective=None):
        """Guarda el horario si mejora. Coste: el evaluador si está, si no el del solver."""
        if evaluate_schedule is not None:
            evaluation = evaluate_schedule(schedule, self.instance)
            if not evaluation.feasible:
                return
            cost = evaluation.total_penalty
        else:
            cost = solver_objective
        if self.best_solution is None or cost is None or (
            self.objective_value is not None and cost < self.objective_value
        ):
            self.best_solution = schedule
            self.objective_value = cost

    def _recover_highs_schedules(self, path, column_count):
        if not path.is_file():
            return
        decisions = {var.name(): key for key, var in self.variables.items()}
        with path.open(encoding="utf-8") as report:
            for line in report:
                if not line.startswith("Objective "):
                    continue
                try:
                    objective = float(line.split()[1])
                except (IndexError, ValueError):
                    objective = None
                if next(report, "").split() != ["#", "Columns", str(column_count)]:
                    continue
                schedule = [[OFF] * self.number_of_days for _ in self.nurses]
                seen = set()
                valid = True
                for _ in range(column_count):
                    row = next(report, "").split()
                    if len(row) != 2:
                        return  # El último bloque puede estar incompleto.
                    name, raw = row
                    if name not in decisions:
                        continue
                    nurse, day, shift = decisions[name]
                    value = float(raw)
                    if name in seen or not (abs(value) <= 1e-6 or abs(value - 1) <= 1e-6):
                        valid = False
                    seen.add(name)
                    if value > 0.5:
                        if schedule[nurse][day] != OFF:
                            valid = False
                        schedule[nurse][day] = shift
                if valid and len(seen) == len(decisions):
                    self._keep_if_better(schedule, objective)

    def _solve(self, solver, solve_deadline, report_path=None):
        # En OR-Tools 9.14, la interfaz Solve() de HiGHS omite SetTimeLimit.
        request = None
        if report_path is not None:
            request = linear_solver_pb2.MPModelRequest(
                solver_type=linear_solver_pb2.MPModelRequest.HIGHS_MIXED_INTEGER_PROGRAMMING,
                solver_specific_parameters=(
                    f"threads=1,mip_improving_solution_file={report_path.as_posix()}"
                ),
            )
            solver.ExportModelToProto(request.model)

        milliseconds = int((solve_deadline - time.monotonic()) * 1000)
        if milliseconds < 1:
            self.deadline_reached = True
            return None
        self.solver_limit_seconds = milliseconds / 1000
        if request is None:
            solver.SetTimeLimit(milliseconds)
            return solver.Solve()

        request.solver_time_limit_seconds = self.solver_limit_seconds
        response = linear_solver_pb2.MPSolutionResponse()
        solver.SolveWithProto(request, response)
        if (response.status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE)
                and len(response.variable_value) == solver.NumVariables()):
            if not solver.LoadSolutionFromProto(response):
                raise RuntimeError("HiGHS devolvió una solución que no se pudo cargar")
            self._keep_if_better(self._extract_solution(), response.objective_value)
        return response.status

    def run(self):
        """Ejecuta lectura, construcción, resolución y extracción con un límite común."""
        started = time.monotonic()
        # El plazo lo fija quien llama (120 s en los experimentos, el del torneo después).
        budget = self.time_deadline
        deadline = started + budget
        if self.absolute_deadline is not None:
            deadline = min(deadline, self.absolute_deadline)
        self.best_solution = None
        self.objective_value = None
        self.solver_status = None
        self.solver_limit_seconds = None
        self.deadline_reached = False
        self.phase_seconds = dict.fromkeys(("read", "build", "solve", "extract", "total"))

        try:
            if started >= deadline:
                return
            self.read_problem_instance(self.problem_path)
            build_started = time.monotonic()
            self.phase_seconds["read"] = build_started - started
            if build_started >= deadline:
                return

            solver = self._build_model(deadline)
            self.phase_seconds["build"] = time.monotonic() - build_started
            if solver is None:
                return

            # Reserva una parte del presupuesto para extraer y devolver el horario.
            highs = self.solver_type.upper() in ("HIGHS", "HIGHS_MIXED_INTEGER_PROGRAMMING")
            reserve = min(3.0, budget * 0.15) if highs else min(1.0, budget * 0.05)
            # 6. Resolución y lectura del estado del solver.
            solve_started = time.monotonic()
            if highs:
                # El analizador de opciones de OR-Tools separa por espacio, coma e igual.
                base = tempfile.gettempdir()
                if any(c in base for c in " ,=\r\n"):
                    base = "."
                with tempfile.TemporaryDirectory(dir=base) as directory:
                    folder = Path(directory)
                    if base == ".":
                        folder = Path(folder.name)
                    report = folder / "incumbents.sol"
                    self.solver_status = self._solve(solver, deadline - reserve, report)
                    extract_started = time.monotonic()
                    if extract_started < deadline:
                        self._recover_highs_schedules(report, solver.NumVariables())
            else:
                self.solver_status = self._solve(solver, deadline - reserve)
                extract_started = time.monotonic()
                if extract_started < deadline and self.solver_status in (
                    pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE,
                ):
                    self._keep_if_better(self._extract_solution(), solver.Objective().Value())
            self.phase_seconds["solve"] = extract_started - solve_started
            self.phase_seconds["extract"] = time.monotonic() - extract_started
        finally:
            finished = time.monotonic()
            self.phase_seconds["total"] = finished - started
            if finished >= deadline:
                self.deadline_reached = True
                self.best_solution = None
                self.objective_value = None

    def _extract_solution(self):
        solution = [[OFF] * self.number_of_days for _ in self.nurses]
        for nurse_index, schedule in enumerate(solution):
            for day in range(self.number_of_days):
                for shift in self.shifts:
                    shift_id = shift["shift_id"]
                    variable = self.variables.get((nurse_index, day, shift_id))
                    if variable is not None and variable.solution_value() > 0.5:
                        schedule[day] = shift_id
                        break
        return solution

    def get_best_solution(self):
        """Devuelve una copia del horario en el formato del torneo."""
        if self.best_solution is None:
            return []
        return [row[:] for row in self.best_solution]
