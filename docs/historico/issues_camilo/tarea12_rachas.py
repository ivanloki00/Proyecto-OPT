"""Formulación y pruebas de las rachas de trabajo (S3) y descanso (S4).

Desde la raíz del repositorio: python -B docs/historico/issues_camilo/tarea12_rachas.py
Requiere OR-Tools con SCIP. Se reutiliza la instancia sintética disponible en
src/test_schedule_evaluator.py. Las expectativas se calculan a mano y se
comprueban también con el evaluador común. Los casos de referencia del issue
#11 se verifican además en src/test_milp_hand_cases.py, que compara ambas
familias de rachas por separado.

Formulación usada en src/milp.py
---------------------------------
Para cada persona n y día d = 0, ..., D-1, w[n,d] es la suma de las
variables binarias x[n,d,s] de los turnos s para los que está cualificada.
La unicidad diaria hace binaria esa suma. Se aplica la misma formulación a
q[d] = w[n,d] (trabajo) y q[d] = 1 - w[n,d] (descanso), con sus propios
límites m (mínimo) y M (máximo). Se toma q[-1] = q[D] = 0 fuera del horizonte.

Déficit. Para cada longitud l de 1 a min(m-1, D) y cada inicio i de 0 a D-l,
el indicador z[i,l] vale 1 si q[i], ..., q[i+l-1] valen 1 y los dos días
adyacentes valen 0. El indicador identifica una racha completa de inicio i,
final i+l-1 y longitud l. En un borde se omite el literal adyacente porque
ya vale 1 tras complementar el cero exterior. El coste es (m-l) * z[i,l].

Exceso. Para M >= 0, se añade un indicador u[i] por cada ventana completa
de M+1 días activos. Cada una cuesta 1. En una racha de longitud L caben
max(0, L-M) ventanas de ese tamaño, exactamente el exceso del evaluador.
Si el JSON admite M < 0, las ventanas de un día cuentan L y se añade -M por
cada inicio, detectado con q[i] y 1-q[i-1]. Los días de otra racha quedan
separados por un cero, así que ninguna ventana válida cruza ese intervalo.

Para cualquier lista de K literales binarios a[j], el indicador t tiene
cotas 0 <= t <= 1 y restricciones t <= a[j] para todo j y
t >= sum(a[j]) - K + 1. Con asignaciones enteras queda fijado en 0 o 1.
Los coeficientes del objetivo son no negativos. Las dos familias se guardan
por separado en streak_terms y se añaden a demanda y asignaciones.
Las condiciones de cobertura, habilidades y unicidad usan las x originales.
"""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from milp import MILP
from schedule_evaluator import OFF, evaluate_schedule
from test_schedule_evaluator import make_instance


class ObservedMILP(MILP):
    """Permite fijar el horario y leer los costes antes de liberar el solver."""

    def __init__(self, path, schedule=None, extra_assignments=()):
        super().__init__(10, path)
        self.schedule = schedule
        self.extra_assignments = extra_assignments

    def _create_decision_variables(self, solver):
        super()._create_decision_variables(solver)
        if self.schedule is not None:
            for (nurse, day, shift), variable in self.variables.items():
                value = int(self.schedule[nurse][day] == shift)
                variable.SetBounds(value, value)
        for key in self.extra_assignments:
            self.variables[key].SetBounds(1, 1)

    def _extract_solution(self):
        self.streak_costs = {
            family: sum(indicator.solution_value() * weight for indicator, weight in terms)
            for family, terms in self.streak_terms.items()
        }
        return super()._extract_solution()


def make_case(primary_schedule, minimum=2, maximum=3):
    """La persona bajo prueba puede trabajar o librar sin perder cobertura."""
    instance = make_instance()
    primary, cover_e = instance["nurses"]
    cover_l = {**cover_e, "nurse_id": 2}
    instance["nurses"].append(cover_l)
    days = instance["number_of_days"]
    primary.update(
        min_consecutive_days=minimum,
        max_consecutive_days=maximum,
        min_consecutive_free_days=minimum,
        max_consecutive_free_days=maximum,
        complete_weekends=False,
        same_shift_weekend=False,
        unwanted_patterns=[],
    )
    for nurse in (cover_e, cover_l):
        nurse.update(min_consecutive_days=0, min_consecutive_free_days=0)
    instance["skills"].append("HeadNurse")
    instance["shifts"][1]["needed_skill"] = "HeadNurse"
    cover_l["skills"] = ["HeadNurse"]
    instance["shifts"][0]["demand"] = [1 + int(day == "E") for day in primary_schedule]
    return instance, [primary_schedule, ["E"] * days, ["L"] * days]


class StreakTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "instance.json"

    def solve(self, instance, schedule=None, extra_assignments=()):
        self.path.write_text(json.dumps(instance), encoding="utf-8")
        model = ObservedMILP(self.path, schedule, extra_assignments)
        model.run()
        return model

    def assert_costs(self, instance, schedule, work, rest, *, pin=True):
        model = self.solve(instance, schedule if pin else None)
        self.assertEqual(model.get_best_solution(), schedule)
        evaluated = evaluate_schedule(schedule, instance)
        self.assertTrue(evaluated.feasible, evaluated.violations)
        for family, expected in (("working_streaks", work), ("free_streaks", rest)):
            self.assertEqual(evaluated.penalties[family], expected, family)
            self.assertAlmostEqual(model.streak_costs[family], expected, places=6, msg=family)
        base_cost = evaluated.penalties["demand"] + evaluated.penalties["assignments"]
        self.assertAlmostEqual(model.objective_value, base_cost + work + rest, places=6)

    def test_min_max_and_both_borders_for_each_family(self):
        days = 7
        # Con límites [2, 3], estos son los costes calculados a mano.
        # Longitud, coste de la racha, coste complementario en borde e interior.
        expectations = [(1, 1, 3, 1), (2, 0, 2, 0), (3, 0, 1, 0), (4, 1, 0, 1)]
        for active, inactive in (("E", OFF), (OFF, "E")):
            for length, active_cost, edge_cost, interior_cost in expectations:
                # A izquierda o derecha hay una sola racha complementaria.
                # En el interior hay dos, de longitudes 2 y days-length-2.
                cases = ((0, edge_cost), (2, interior_cost), (days - length, edge_cost))
                for start, inactive_cost in cases:
                    with self.subTest(active=active, length=length, start=start):
                        row = [inactive] * days
                        row[start:start + length] = [active] * length
                        instance, schedule = make_case(row)
                        work, rest = active_cost, inactive_cost
                        if active == OFF:
                            work, rest = rest, work
                        self.assert_costs(instance, schedule, work, rest)

    def test_whole_horizon_and_separate_runs(self):
        # Longitud 7 supera el máximo 3 en 4. No hay rachas de la clase opuesta.
        for row, work, rest in ((["E"] * 7, 4, 0), ([OFF] * 7, 0, 4)):
            with self.subTest(row=row):
                self.assert_costs(*make_case(row), work, rest)
        # Trabajo 1 y 4. Descanso 1 y 1. Cada una de las cuatro rachas cuesta 1.
        self.assert_costs(*make_case(["E", OFF, "E", "E", "E", "E", OFF]), 2, 2)

    def test_contract_limits_beyond_the_horizon_and_negative_maximum(self):
        row = ["E"] * 7
        self.assert_costs(*make_case(row, minimum=9, maximum=10), 2, 0)
        self.assert_costs(*make_case(row, minimum=-2, maximum=-1), 8, 0)

    def test_normal_entry_point_optimizes_streaks(self):
        # El óptimo libre puede alcanzar coste cero con rachas de longitud 2 y 3.
        row = ["E", "E", OFF, OFF, "E", "E", "E"]
        instance, _ = make_case(row)
        model = self.solve(instance)
        evaluated = evaluate_schedule(model.get_best_solution(), instance)
        self.assertTrue(evaluated.feasible, evaluated.violations)
        self.assertAlmostEqual(model.objective_value, 0, places=6)
        for family, cost in model.streak_costs.items():
            self.assertAlmostEqual(cost, evaluated.penalties[family], places=6)

    def test_hard_constraints(self):
        instance, schedule = make_case(["E"] * 7)
        model = self.solve(instance, schedule)
        self.assertEqual(model.get_best_solution(), schedule)
        self.assertNotIn((0, 0, "L"), model.variables)

        uncovered = [row[:] for row in schedule]
        uncovered[2][0] = OFF
        self.assertEqual(self.solve(instance, uncovered).get_best_solution(), [])

        instance["nurses"][0]["skills"].append("HeadNurse")
        double_shift = self.solve(instance, schedule, extra_assignments=[(0, 0, "L")])
        self.assertEqual(double_shift.get_best_solution(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
