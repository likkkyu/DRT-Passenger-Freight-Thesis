"""Create paper-facing statistics from immutable lazy-v4 formal reports.

The experimental unit is an N100 instance.  The three adaptation-seed
predictions are averaged *within* each instance before nonparametric bootstrap
resampling, so 300 model-instance evaluations are never treated as 300
independent observations.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Callable


SEEDS = (314159, 271828, 161803)
FINAL_DATASET_SEED = 2026111901
BOOTSTRAP_SEED = 20261116
BOOTSTRAP_REPLICATES = 20_000


def _quantile(sorted_values: list[float], probability: float) -> float:
    position = probability * (len(sorted_values) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    fraction = position - lower
    return sorted_values[lower] * (1.0 - fraction) + sorted_values[upper] * fraction


def _summarize_metric(
    reports: list[dict], getter: Callable[[dict], float], rng: random.Random
) -> dict:
    by_seed = [[float(getter(row)) for row in report["rows"]] for report in reports]
    sample_count = len(by_seed[0])
    if any(len(values) != sample_count for values in by_seed):
        raise ValueError("final reports do not have equal instance counts")
    within_instance = [
        sum(seed_values[index] for seed_values in by_seed) / len(by_seed)
        for index in range(sample_count)
    ]
    bootstrap = sorted(
        sum(within_instance[rng.randrange(sample_count)] for _ in range(sample_count))
        / sample_count
        for _ in range(BOOTSTRAP_REPLICATES)
    )
    return {
        "mean": sum(within_instance) / sample_count,
        "paired_instance_bootstrap_95pct_ci": [
            _quantile(bootstrap, 0.025),
            _quantile(bootstrap, 0.975),
        ],
        "per_seed_means": [sum(values) / sample_count for values in by_seed],
        "instance_count": sample_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("formal_root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.formal_root.resolve()

    frozen = json.loads((root / "FROZEN_CHECKPOINTS.json").read_text())
    if frozen.get("status") != "frozen_before_final_test":
        raise ValueError("checkpoints were not frozen before final testing")

    reports = []
    for seed in SEEDS:
        report = json.loads((root / f"seed_{seed}/final_test/report.json").read_text())
        summary = report.get("summary", {})
        if (
            report.get("status") != "passed"
            or report.get("dataset_seed") != FINAL_DATASET_SEED
            or report.get("samples") != 100
            or len(report.get("rows", [])) != 100
        ):
            raise ValueError(f"incomplete final report for seed {seed}")
        if (
            summary.get("hard_violations") != 0
            or summary.get("unfulfilled") != 0
            or summary.get("all_trips_at_least_four") is not True
            or summary.get("all_objectives_finite") is not True
        ):
            raise ValueError(f"invalid final routes for seed {seed}")
        reports.append(report)

    metrics = {
        "service_rate": lambda row: row["audit"]["completed"] / 100.0,
        "objective": lambda row: row["cost"]["objective"],
        "raw_cost_cny": lambda row: row["cost"]["raw_cost"],
        "energy_cost_cny": lambda row: row["cost"]["energy"],
        "cargo_delay_cost_cny": lambda row: row["cost"]["cargo_delay_cost"],
        "vehicle_cost_cny": lambda row: row["cost"]["vehicle_cost"],
        "distance_km": lambda row: row["cost"]["distance"],
        "inference_seconds": lambda row: row["inference_seconds"],
    }
    rng = random.Random(BOOTSTRAP_SEED)
    result = {
        "status": "completed",
        "claim_boundary": (
            "fine-tuning-seed variability conditional on one fixed legacy source "
            "checkpoint"
        ),
        "experimental_unit": (
            "100 paired N100 instances; three adaptation-seed predictions are "
            "averaged within instance before bootstrap resampling"
        ),
        "dataset_seed": FINAL_DATASET_SEED,
        "adaptation_seeds": list(SEEDS),
        "bootstrap": {
            "seed": BOOTSTRAP_SEED,
            "replicates": BOOTSTRAP_REPLICATES,
            "method": "nonparametric percentile bootstrap over paired instances",
        },
        "metrics": {
            name: _summarize_metric(reports, getter, rng)
            for name, getter in metrics.items()
        },
        "per_seed_audit_overhead_seconds_per_instance": [
            (
                report["elapsed_seconds"]
                - sum(row["inference_seconds"] for row in report["rows"])
            )
            / report["samples"]
            for report in reports
        ],
        "hard_violations": 0,
        "unfulfilled": 0,
        "all_trips_at_least_four": True,
    }
    output = args.output or root / "FORMAL_FINAL_STATISTICS.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
