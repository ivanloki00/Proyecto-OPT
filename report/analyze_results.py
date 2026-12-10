"""Summarize final 120 s JSONL runs without inventing missing experiments.

Usage (repository root):
    python report/analyze_results.py files/results.jsonl
    python report/analyze_results.py files/results.jsonl --markdown report/FINAL_RESULTS.md

Standard library only; does not execute algorithms and does not alter raw logs.
"""
import argparse
import collections
import json
import math
import statistics
from pathlib import Path

INSTANCES = tuple(f"{i:02d}.json" for i in range(1, 8))
EXPECTED_REPS = {"milp": 3, "metaheuristic": 10, "vns_tabu": 10, "random_search": 10, "genetic": 10}
EXPECTED_CONFIGS = {("milp", c) for c in ("scip", "cbc", "highs")} | {
    (m, "default") for m in EXPECTED_REPS if m != "milp"
}
VALID_STATUS = {"OK", "INFEASIBLE", "NO_SOLUTION", "TIMEOUT", "ERROR"}
REQUIRED = {
    "run_id", "method", "config", "instance", "repetition",
    "deadline", "status", "feasible", "objective", "elapsed",
    "seed", "commit"
}


def load(path):
    records = []
    seen = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
        missing = REQUIRED - row.keys()
        if missing:
            raise ValueError(f"line {lineno}: missing {sorted(missing)}")
        rid = row["run_id"]
        if rid in seen:
            raise ValueError(f"line {lineno}: duplicate run_id {rid!r}")
        seen.add(rid)
        records.append(row)
    if not records:
        raise ValueError("JSONL file has no records")
    return records


def verify(records):
    errors = []
    warns = []
    commits = {str(r["commit"]) for r in records}
    if len(commits) != 1 or "unknown" in commits:
        warns.append(f"Mixed or unknown commits: {sorted(commits)}; do not aggregate without checking versions.")
    for row in records:
        ident = row["run_id"]
        if row["instance"] not in INSTANCES:
            errors.append(f"{ident}: unexpected instance {row['instance']!r}")
        if row["deadline"] != 120:
            errors.append(f"{ident}: deadline {row['deadline']} instead of 120 s")
        if type(row["repetition"]) is not int or row["repetition"] < 0:
            errors.append(f"{ident}: invalid repetition")
        if not isinstance(row["elapsed"], (int, float)) or not math.isfinite(row["elapsed"]) or row["elapsed"] < 0:
            errors.append(f"{ident}: invalid elapsed")
        if row["status"] not in VALID_STATUS:
            errors.append(f"{ident}: unknown status")
        if (row["method"], row["config"]) not in EXPECTED_CONFIGS:
            errors.append(f"{ident}: unexpected method/config")
        expected_id = f"{row['method']}|{row['config']}|{row['instance']}|{row['repetition']}"
        if ident != expected_id:
            errors.append(f"{ident}: inconsistent run_id")
        if row["instance"] in INSTANCES and isinstance(row["repetition"], int):
            expected_seed = 2026 + 1000 * INSTANCES.index(row["instance"]) + row["repetition"]
            if row["seed"] != expected_seed:
                errors.append(f"{ident}: incorrect paired seed")
        if row["status"] == "OK":
            if isinstance(row["elapsed"], (int, float)) and row["elapsed"] > 120:
                errors.append(f"{ident}: OK beyond deadline")
            if row["feasible"] is not True:
                errors.append(f"{ident}: OK without feasible=True")
            if not isinstance(row["objective"], (int, float)) or not math.isfinite(row["objective"]):
                errors.append(f"{ident}: OK without finite objective")
        else:
            if row["objective"] is not None:
                errors.append(f"{ident}: non-OK result has a numeric objective")
            if row["feasible"] is True:
                errors.append(f"{ident}: non-OK result marked feasible")
    groups = collections.defaultdict(list)
    for row in records:
        groups[(row["method"], row["config"], row["instance"])].append(row)
    methods = {(r["method"], r["config"]) for r in records}
    for method, config in sorted(methods | EXPECTED_CONFIGS):
        expected = EXPECTED_REPS.get(method)
        for instance in INSTANCES:
            rows = groups.get((method, config, instance), [])
            reps = {r["repetition"] for r in rows}
            if not rows:
                warns.append(f"{method}/{config}/{instance}: no executions")
            elif expected is not None and reps != set(range(expected)):
                warns.append(
                    f"{method}/{config}/{instance}: repetitions {sorted(reps)}, expected 0..{expected-1}"
                )
            elif expected is None:
                warns.append(f"{method}/{config}: no predefined repetition target; check protocol")
    return errors, warns, groups


def fmt(value):
    return "—" if value is None else f"{value:.2f}"


def build_report(records, errors, warns, groups):
    lines = [
        "# Final experiment audit (auto-generated)",
        "",
        "**This report is descriptive; it does not establish statistical significance.**",
        "No missing, infeasible or timed-out run is silently discarded.",
        "",
        f"Input records: **{len(records)}**.",
        f"Unique commits: `{', '.join(sorted({str(r['commit']) for r in records}))}`.",
        "",
        f"**Audit:** {len(errors)} error(s), {len(warns)} warning(s).",
    ]
    if errors:
        lines += ["", "## Blocking errors"] + [f"- {s}" for s in errors]
    if warns:
        lines += ["", "## Warnings"] + [f"- {s}" for s in warns]
    lines += [
        "", "## Per-instance results",
        "",
        "| Method | Config | Instance | Runs | Valid | Feasible % | Best | Median valid | Mean valid | SD valid | Median wall time (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"
    ]
    for (method, config, instance), rows in sorted(groups.items()):
        valid = [r for r in rows if r["status"] == "OK" and r["feasible"] is True
                 and isinstance(r["objective"], (int, float)) and math.isfinite(r["objective"])]
        scores = [r["objective"] for r in valid]
        times = [r["elapsed"] for r in rows if isinstance(r["elapsed"], (int, float)) and math.isfinite(r["elapsed"])]
        lines.append(
            f"| {method} | {config} | {instance} | {len(rows)} | {len(valid)} "
            f"| {100 * len(valid)/len(rows):.1f} "
            f"| {fmt(min(scores) if scores else None)} "
            f"| {fmt(statistics.median(scores) if scores else None)} "
            f"| {fmt(statistics.mean(scores) if scores else None)} "
            f"| {fmt(statistics.stdev(scores) if len(scores) >= 2 else None)} "
            f"| {fmt(statistics.median(times) if times else None)} |"
        )
    lines += [
        "", "## Interpretation limits",
        "",
        "- Mean/median/SD of objective scores use only feasible successful runs; **always report the success fraction alongside them**.",
        "- The intended tournament considers missing/invalid runs as infinity; do not use the success-only means as the official ranking.",
        "- Do not perform paired tests without complete genuinely paired runs, consistent algorithm versions and suitable statistical assumptions.",
        "- The source file and its commit IDs must be archived with the IEEE report.",
        ""
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("jsonl", type=Path, help="Final JSONL results (not 20 s pilot)")
    parser.add_argument("--markdown", type=Path, help="Optional Markdown output path")
    args = parser.parse_args()
    records = load(args.jsonl)
    errors, warnings, groups = verify(records)
    report = build_report(records, errors, warnings, groups)
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(report, encoding="utf-8")
        print(f"Written {args.markdown}")
    else:
        print(report)
    if errors:
        raise SystemExit(2)
    if warnings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
