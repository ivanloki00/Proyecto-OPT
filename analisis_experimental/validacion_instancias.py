import json 
import csv
import time
from pathlib import Path
from files.schedule_evaluator import evaluate_schedule, OFF

ROOT_DIR = Path(__file__).resolve().parent.parent
INSTANCES_DIR = ROOT_DIR / "instances"
RESULTS_DIR = ROOT_DIR / "analisis_experimental"

def load_instance(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)

def create_empty_schedule(instance):
    days = instance["number_of_days"]
    nurses = instance["nurses"]

    return [[OFF for _ in range(days)] for _ in nurses]

def create_feasible_schedule(instance):
    schedule = create_empty_schedule(instance)

    nurses = instance["nurses"]
    shifts = instance["shifts"]
    days = instance["number_of_days"]

    for day in range(days):
        assigned_nurses = set()

        for shift in shifts:
            shift_id = shift["shift_id"]
            required_skill = shift["needed_skill"]

            for i, nurse in enumerate(nurses):
                if (
                    i not in assigned_nurses
                    and required_skill in nurse["skills"]
                ):
                    schedule[i][day] = shift_id
                    assigned_nurses.add(i)
                    break
            else:
                raise ValueError(
                    f"No qualified nurse available for "
                    f"{shift_id} on day {day}"
                )

    return schedule

def create_unqualified_schedule(instance):
    schedule = create_feasible_schedule(instance)

    nurses = instance["nurses"]
    shifts = instance["shifts"]

    for shift in shifts:
        required_skill = shift["needed_skill"]

        for i, nurse in enumerate(nurses):
            if (
                required_skill not in nurse["skills"]
                and schedule[i][0] == OFF
            ):
                schedule[i][0] = shift["shift_id"]
                return schedule

    raise ValueError(
        "Could not create an unqualified assignment"
    )

def evaluate_control_cases(instance, instance_name):
    cases = [
        ("feasible", create_feasible_schedule(instance), True, 0),
        ("empty",
             create_empty_schedule(instance),
            False,
            instance["number_of_days"] * len(instance["shifts"]),),       
        ("unqualified", create_unqualified_schedule(instance), False, 1),
    ]

    results = []

    for name, schedule, expected_feasible, expected_violations in cases:

        start = time.perf_counter()

        evaluation = evaluate_schedule(schedule, instance)

        elapsed = time.perf_counter() - start

        passed = (
            evaluation.feasible == expected_feasible
            and len(evaluation.violations) == expected_violations
        )

        result = {
            "instance": instance_name,
            "case": name,
            "feasible": evaluation.feasible,
            "expected_feasible": expected_feasible,
            "hard_violations": len(evaluation.violations),
            "expected_violations": expected_violations,
            "total_penalty": evaluation.total_penalty,
            "evaluation_time": elapsed,
            "passed": passed,
        }

        result.update(evaluation.penalties)
        results.append(result)

    return results

def save_results(results):
    output_path = RESULTS_DIR / "resultados_validacion.csv"

    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)

    print(f"\nResultados guardados en: {output_path}")



def main():
    instance_paths = sorted(INSTANCES_DIR.glob("*.json"))
    all_results = []

    for path in instance_paths:
        instance = load_instance(path)

        results = evaluate_control_cases(instance, path.stem)
        all_results.extend(results)

        print(f"\nInstancia: {path.stem}")

        for result in results:
            status = "PASS" if result["passed"] else "FAIL"

            print(
                f"  {result['case']:15} "
                f"| {status} "
                f"| Violaciones: {result['hard_violations']:3} "
                f"| Penalización: {result['total_penalty']}"
            )

    save_results(all_results)

    passed = sum(result["passed"] for result in all_results)

    print(f"\nPruebas superadas: {passed}/{len(all_results)}")



if __name__ == "__main__":
    main()