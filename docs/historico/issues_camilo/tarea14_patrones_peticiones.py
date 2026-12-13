"""Formulación y pruebas de patrones y peticiones (S7, S8 y S9).

Desde la raíz del repositorio: python -B docs/historico/issues_camilo/tarea14_patrones_peticiones.py
Requiere OR-Tools con SCIP.

Formulación usada en src/milp.py
---------------------------------
Sea x[n,d,s] la variable binaria de asignación de un turno permitido.
La unicidad diaria hace que w[n,d] = sum_s x[n,d,s] valga 0 o 1. Para
comprobar un turno concreto se usa x[n,d,s]. Para comprobar OFF se usa
1 - w[n,d]. Un turno imposible por habilidad equivale a cero.

S7. En un horizonte de D días, un patrón de K símbolos se revisa para
cada inicio d de 0 a D-K.
Sean a[j] las expresiones de coincidencia para los días d+j. El indicador
p[n,patrón,d] queda entre 0 y 1, con p <= a[j] para cada j y
p >= sum_j a[j] - K + 1. Con asignaciones enteras, vale 1 exactamente
cuando coinciden los K símbolos. Cada p tiene peso 1. Los inicios son
independientes, de modo que cuatro noches contienen dos ventanas N-N-N.
Si K > D o algún símbolo es imposible, la ventana aporta cero.

S8. Por cada entrada de days_off_requests se suma w[n,d]. Se conserva la
indexación del evaluador. Un índice entre -D y -1 consulta el día D+d.
Si d < -D o d >= D, la construcción lanza IndexError como el evaluador.

S9. Por cada petición de shift_off_requests con 0 <= d < D se añade el
indicador del turno solicitado. Un turno distinto tiene coste cero.
Los índices fuera de ese intervalo se ignoran. Las entradas duplicadas
aportan una unidad por cada incumplimiento en ambas familias de peticiones.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tarea12_rachas import ObservedMILP
from schedule_evaluator import OFF, evaluate_schedule
from test_schedule_evaluator import make_instance


class PreferenceMILP(ObservedMILP):
    """Lee las tres contribuciones antes de que run() libere el solver."""

    def _extract_solution(self):
        self.preference_costs = {
            family: sum(term.solution_value() for term in terms)
            for family, terms in self.preference_terms.items()
        }
        return super()._extract_solution()


def make_case(primary_schedule):
    """Tres personas cubren los turnos y una cuarta activa las preferencias."""
    instance = make_instance()
    primary, cover_e = instance["nurses"]
    days = instance["number_of_days"]
    instance["nurses"].extend({**cover_e, "nurse_id": nurse_id} for nurse_id in (2, 3))
    instance["shifts"].append({"shift_id": "N", "needed_skill": "Nurse", "demand": [1] * days})
    primary.update(complete_weekends=False, same_shift_weekend=False, unwanted_patterns=[])
    for shift in instance["shifts"]:
        shift["demand"] = [1 + int(day == shift["shift_id"]) for day in primary_schedule]
    return instance, [primary_schedule, ["E"] * days, ["L"] * days, ["N"] * days]


class PreferenceTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "instance.json"

    def solve(self, instance, schedule=None, extra_assignments=()):
        self.path.write_text(json.dumps(instance), encoding="utf-8")
        model = PreferenceMILP(self.path, schedule, extra_assignments)
        model.run()
        return model

    def assert_costs(self, instance, schedule, *, patterns=0, days_off=0, shift_off=0):
        model = self.solve(instance, schedule)
        self.assertEqual(model.get_best_solution(), schedule)
        evaluated = evaluate_schedule(schedule, instance)
        self.assertTrue(evaluated.feasible, evaluated.violations)
        expected = {"unwanted_patterns": patterns, "days_off": days_off, "shift_off": shift_off}
        for family, cost in expected.items():
            self.assertEqual(evaluated.penalties[family], cost, family)
            self.assertAlmostEqual(model.preference_costs[family], cost, places=6, msg=family)
        # En esta instancia sintética, ambas penalizaciones de fin de semana valen cero.
        self.assertAlmostEqual(model.objective_value, evaluated.total_penalty, places=6)
        return model

    def test_single_and_multiple_symbols_with_matches_at_both_ends(self):
        row = ["E", "L", "N", OFF, "E", "L", "N"]
        instance, schedule = make_case(row)
        instance["nurses"][0]["unwanted_patterns"] = ["N", "E-L-N", "N-E"]
        # N aparece en los días 2 y 6, E-L-N en los inicios 0 y 4 y N-E nunca.
        self.assert_costs(instance, schedule, patterns=4)

    def test_overlapping_and_repeated_patterns_with_off(self):
        row = ["N", "N", "N", "N", OFF, "E", "E"]
        instance, schedule = make_case(row)
        instance["nurses"][0]["unwanted_patterns"] = ["N-N-N", "N-N-N", "OFF-E", "E-E"]
        # Dos ventanas por cada N-N-N repetido, una OFF-E y una E-E.
        self.assert_costs(instance, schedule, patterns=6)

    def test_incomplete_and_impossible_windows(self):
        instance, schedule = make_case(["E"] * 7)
        instance["skills"].append("HeadNurse")
        instance["shifts"][1]["needed_skill"] = "HeadNurse"
        instance["nurses"][2]["skills"] = ["HeadNurse"]
        primary = instance["nurses"][0]
        primary["unwanted_patterns"] = ["E-E-E-E-E-E-E-E", "E-L", "X"]
        primary["days_off_requests"] = [0]
        primary["shift_off_requests"] = [{"day": 0, "shift_type": "L"}]
        model = self.assert_costs(instance, schedule, days_off=1)
        self.assertEqual(model.preference_terms["unwanted_patterns"], [])
        self.assertEqual(model.preference_terms["shift_off"], [])
        self.assertNotIn((0, 0, "L"), model.variables)

    def test_day_and_shift_requests_accumulate_independently(self):
        row = ["E", OFF, "L", OFF, "N", OFF, "E"]
        instance, schedule = make_case(row)
        primary = instance["nurses"][0]
        primary["days_off_requests"] = [0, 0, 1, -1, -7]
        primary["shift_off_requests"] = [
            {"day": day, "shift_type": shift}
            for day, shift in (
                (0, "E"), (0, "E"), (0, "L"), (1, "E"), (1, OFF),
                (2, "L"), (4, "N"), (6, "L"), (-1, "E"), (7, "E"),
            )
        ]
        # S8 cuenta 0 dos veces, -1 y -7. S9 cuenta dos E en día 0,
        # OFF en día 1, L en día 2 y N en día 4. Los días -1 y 7 de S9 se omiten.
        self.assert_costs(instance, schedule, days_off=4, shift_off=5)

    def test_invalid_day_off_indices_raise_as_in_evaluator(self):
        for day in (7, -8):
            with self.subTest(day=day):
                instance, schedule = make_case(["E"] * 7)
                instance["nurses"][0]["days_off_requests"] = [day]
                with self.assertRaises(IndexError):
                    evaluate_schedule(schedule, instance)
                with self.assertRaises(IndexError):
                    self.solve(instance, schedule)

    def test_normal_entry_point_and_hard_constraints(self):
        instance, schedule = make_case(["E"] * 7)
        primary = instance["nurses"][0]
        primary["unwanted_patterns"] = ["E"]
        primary["days_off_requests"] = [0]
        primary["shift_off_requests"] = [{"day": 0, "shift_type": "E"}]
        model = self.solve(instance)
        result = evaluate_schedule(model.get_best_solution(), instance)
        self.assertTrue(result.feasible, result.violations)
        self.assertAlmostEqual(model.objective_value, result.total_penalty, places=6)
        for family, cost in model.preference_costs.items():
            self.assertAlmostEqual(cost, result.penalties[family], places=6, msg=family)

        uncovered = [row[:] for row in schedule]
        uncovered[3][0] = OFF
        self.assertEqual(self.solve(instance, uncovered).get_best_solution(), [])
        double_shift = self.solve(instance, schedule, extra_assignments=[(0, 0, "L")])
        self.assertEqual(double_shift.get_best_solution(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
