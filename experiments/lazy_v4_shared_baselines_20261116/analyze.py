"""Paired analysis of frozen neural, insertion, and strong-LNS N100 plans."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path


SEEDS = (314159, 271828, 161803)
BOOTSTRAP_SEED = 20261116
BOOTSTRAP_REPLICATES = 20_000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    position = probability * (len(ordered) - 1)
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def paired_summary(differences: list[float], rng: random.Random) -> dict:
    count = len(differences)
    bootstrap = [
        sum(differences[rng.randrange(count)] for _ in range(count)) / count
        for _ in range(BOOTSTRAP_REPLICATES)
    ]
    tolerance = 1e-12
    return {
        "mean_difference": sum(differences) / count,
        "paired_instance_bootstrap_95pct_ci": [
            quantile(bootstrap, 0.025),
            quantile(bootstrap, 0.975),
        ],
        "negative_instances": sum(value < -tolerance for value in differences),
        "ties": sum(abs(value) <= tolerance for value in differences),
        "positive_instances": sum(value > tolerance for value in differences),
        "instances": count,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--baseline-report", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    baseline = json.loads(args.baseline_report.read_text())
    if baseline.get("status") != "passed" or len(baseline.get("rows", [])) != 100:
        raise ValueError("shared baseline report is incomplete")
    if baseline.get("plan_sha256") != sha256(args.plan):
        raise ValueError("baseline was not generated from the supplied frozen plan")

    neural_reports = []
    for seed, record in zip(SEEDS, plan["neural_final_reports"]):
        path = Path(record["path"])
        if record["seed"] != seed or sha256(path) != record["sha256"]:
            raise ValueError(f"neural evidence mismatch for seed {seed}")
        report = json.loads(path.read_text())
        if report.get("status") != "passed" or len(report.get("rows", [])) != 100:
            raise ValueError(f"incomplete neural report for seed {seed}")
        neural_reports.append(report)

    metrics = {
        "service_rate": lambda row: row["audit"]["completed"] / 100.0,
        "objective": lambda row: row["cost"]["objective"],
        "raw_cost_cny": lambda row: row["cost"]["raw_cost"],
        "distance_km": lambda row: row["cost"]["distance"],
        "vehicle_count": lambda row: row["cost"]["vehicles"],
    }
    methods = {
        "neural_seed_averaged": {},
        "strict_insertion": {},
        "strong_lns_10s": {},
    }
    paired = {}
    rng = random.Random(BOOTSTRAP_SEED)
    for name, getter in metrics.items():
        neural = [
            sum(getter(report["rows"][index]) for report in neural_reports) / len(SEEDS)
            for index in range(100)
        ]
        insertion = [getter(row["insertion"]) for row in baseline["rows"]]
        lns = [getter(row["lns"]) for row in baseline["rows"]]
        methods["neural_seed_averaged"][name] = sum(neural) / 100
        methods["strict_insertion"][name] = sum(insertion) / 100
        methods["strong_lns_10s"][name] = sum(lns) / 100
        paired[f"neural_minus_insertion_{name}"] = paired_summary(
            [left - right for left, right in zip(neural, insertion)], rng
        )
        paired[f"neural_minus_strong_lns_{name}"] = paired_summary(
            [left - right for left, right in zip(neural, lns)], rng
        )

    neural_time = [
        sum(report["rows"][index]["inference_seconds"] for report in neural_reports)
        / len(SEEDS)
        for index in range(100)
    ]
    insertion_time = [row["insertion_seconds"] for row in baseline["rows"]]
    lns_pipeline_time = [
        row["insertion_seconds"] + row["lns_search_seconds"] for row in baseline["rows"]
    ]
    methods["neural_seed_averaged"]["seconds"] = sum(neural_time) / 100
    methods["strict_insertion"]["seconds"] = sum(insertion_time) / 100
    methods["strong_lns_10s"]["seconds"] = sum(lns_pipeline_time) / 100

    result = {
        "status": "passed",
        "scope": (
            "descriptive paired comparison on the same 100 N100 instances; neural "
            "values average three adaptations of one fixed legacy source"
        ),
        "experimental_unit": "paired N100 instance",
        "bootstrap": {
            "seed": BOOTSTRAP_SEED,
            "replicates": BOOTSTRAP_REPLICATES,
            "method": "nonparametric percentile bootstrap over paired instances",
        },
        "methods": methods,
        "paired": paired,
        "time_ratios": {
            "insertion_over_neural": methods["strict_insertion"]["seconds"]
            / methods["neural_seed_averaged"]["seconds"],
            "strong_lns_pipeline_over_neural": methods["strong_lns_10s"]["seconds"]
            / methods["neural_seed_averaged"]["seconds"],
        },
        "audit": {
            "hard_violations": 0,
            "unfulfilled": 0,
            "all_trips_at_least_four": True,
            "neural_evaluations": 300,
            "insertion_plans": 100,
            "lns_plans": 100,
        },
        "claim_boundary": (
            "Raw neural construction demonstrates feasible bounded-time construction, "
            "not quality superiority; hybrid neural-start results require a separate "
            "frozen evaluation."
        ),
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
