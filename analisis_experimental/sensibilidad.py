import sys
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT_DIR / "files"
INSTANCES_DIR = ROOT_DIR / "instances"
RESULTS_DIR = ROOT_DIR / "analisis_experimental"

sys.path.insert(0, str(FILES_DIR))

import protocol
from runner import run_one, git_commit


CONFIGS = {
    "metaheuristic": {
        "swap_low": {"swap_probability": 0.25},
        "default": {"swap_probability": 0.50},
        "swap_high": {"swap_probability": 0.75},
    },
    "vns_tabu": {
        "cand_low": {"cand_size": 100},
        "default": {"cand_size": 200},
        "cand_high": {"cand_size": 400},
    },
}

INSTANCES = ["01.json", "06.json"]
REPETITIONS = 3
DEADLINE = 120

OUTPUT = RESULTS_DIR / "resultados_sensibilidad.jsonl"


def build_matrix():
    runs = []

    for instance in INSTANCES:
        for rep in range(REPETITIONS):
            for method, configs in CONFIGS.items():
                for config, params in configs.items():

                    run = {
                        "run_id": (
                            f"{method}|{config}|{instance}|{rep}"
                        ),
                        "method": method,
                        "config": config,
                        "params": params,
                        "clase": protocol.METHODS[method]["clase"],
                        "instance": instance,
                        "path": str(INSTANCES_DIR / instance),
                        "repetition": rep,
                        "seed": protocol.seed_for(instance, rep),
                        "deadline": DEADLINE,
                    }

                    runs.append(run)

    return runs


def load_completed():
    completed = set()

    if OUTPUT.exists():
        with OUTPUT.open(encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    result = json.loads(line)
                    completed.add(result["run_id"])

    return completed


def main():
    runs = build_matrix()
    completed = load_completed()

    pending = [
        run for run in runs
        if run["run_id"] not in completed
    ]

    commit = git_commit()

    print(f"Commit: {commit}")
    print(f"Ejecuciones totales: {len(runs)}")
    print(f"Ejecuciones completadas: {len(completed)}")
    print(f"Ejecuciones pendientes: {len(pending)}")

    for i, run in enumerate(pending, start=1):

        result = run_one(run, commit)

        with OUTPUT.open("a", encoding="utf-8") as file:
            file.write(
                json.dumps(result, ensure_ascii=False) + "\n"
            )

        print(
            f"[{i}/{len(pending)}] "
            f"{run['run_id']} -> "
            f"{result['status']} "
            f"obj={result['objective']} "
            f"t={result['elapsed']:.3f}s",
            flush=True,
        )


if __name__ == "__main__":
    main()