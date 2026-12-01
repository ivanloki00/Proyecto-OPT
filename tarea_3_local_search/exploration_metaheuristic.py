"""Small EXPLORATORY sensitivity run (not a tuning study).

    python exploration_metaheuristic.py run  INSTANCES_DIR [--seconds 5] [--out exploration_results.csv]
    python exploration_metaheuristic.py summary exploration_results.csv

One parameter is varied at a time around the defaults; every run goes through the
real ``Metaheuristic`` class with a wall-clock budget, sequentially (single thread).
Few instances, few seeds and a short budget: it can show orders of magnitude and
catch bad settings, it cannot select values (no statistical test is done here).
"""
import csv
import sys
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

from metaheuristic import Metaheuristic

INSTANCES = ("01", "04", "06")
SEEDS = (0, 1, 2)
CONFIGS = {
    "default": {},
    "swap_0.0": {"swap_probability": 0.0},
    "swap_0.25": {"swap_probability": 0.25},
    "swap_0.75": {"swap_probability": 0.75},
    "swap_1.0": {"swap_probability": 1.0},
    "tol_1": {"tolerance": 1.0},
    "tol_2": {"tolerance": 2.0},
    "repair_off": {"repair": False},
    "fill_off": {"fill_to_demand": False},
}
FIELDS = ["instance", "config", "seed", "seconds", "initial", "best", "iterations",
          "stop", "valid", "total_seconds"]


def run(directory: Path, seconds: float, out: Path) -> None:
    done = set()
    if out.exists():
        with open(out, newline="") as handle:
            done = {(r["instance"], r["config"], r["seed"]) for r in csv.DictReader(handle)}
    new = not out.exists()
    with open(out, "a", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        if new:
            writer.writeheader()
        for seed in SEEDS:                      # interleaved: drift hits all configs alike
            for name in INSTANCES:
                for config, options in CONFIGS.items():
                    if (name, config, str(seed)) in done:
                        continue
                    mh = Metaheuristic(seconds, str(directory / f"{name}.json"),
                                       seed=seed, **options)
                    assert not mh.ignored_options, mh.ignored_options  # a typo must not pass silently
                    mh.run()
                    r = mh.report
                    writer.writerow({
                        "instance": name, "config": config, "seed": seed, "seconds": seconds,
                        "initial": r["initial_penalty"], "best": r["best_penalty"],
                        "iterations": r["iterations"], "stop": r["stop_reason"],
                        "valid": r["final_valid"], "total_seconds": round(r["total_seconds"], 3)})
                    handle.flush()


def summary(path: Path) -> None:
    rows = list(csv.DictReader(open(path, newline="")))
    best = {(r["instance"], r["config"], r["seed"]): float(r["best"]) for r in rows}
    configs = list(dict.fromkeys(r["config"] for r in rows))
    instances = sorted({r["instance"] for r in rows})
    print(f"{len(rows)} runs, budget {rows[0]['seconds']} s, all valid: "
          f"{all(r['valid'] == 'True' for r in rows)}\n")
    print("| config | " + " | ".join(f"mean best {i} (sd)" for i in instances) +
          " | mean ratio to default | runs better / equal / worse than default |")
    print("|---|" + "---|" * (len(instances) + 2))
    for c in configs:
        cells, ratios, cmp = [], [], [0, 0, 0]
        for i in instances:
            vals = [best[(i, c, s)] for s in sorted({r["seed"] for r in rows})]
            cells.append(f"{mean(vals):.1f} ({pstdev(vals):.1f})")
            for s in sorted({r["seed"] for r in rows}):
                d = best[(i, "default", s)]
                ratios.append(best[(i, c, s)] / d)
                cmp[0 if best[(i, c, s)] < d else 1 if best[(i, c, s)] == d else 2] += 1
        print(f"| {c} | " + " | ".join(cells) + f" | {mean(ratios):.3f} | {cmp[0]} / {cmp[1]} / {cmp[2]} |")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        seconds = float(sys.argv[sys.argv.index("--seconds") + 1]) if "--seconds" in sys.argv else 5.0
        out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else Path("exploration_results.csv")
        run(Path(sys.argv[2]), seconds, out)
    else:
        summary(Path(sys.argv[2]))
