"""Combine final-test reports without treating training seeds as test units."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


SEEDS = [314159, 271828, 161803]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("formal_root")
    args = parser.parse_args()
    root = Path(args.formal_root).resolve()
    frozen = json.loads((root / "FROZEN_CHECKPOINTS.json").read_text())
    if frozen.get("status") != "frozen_before_final_test": raise ValueError("checkpoints not frozen")
    reports = []
    for seed in SEEDS:
        report = json.loads((root / f"seed_{seed}/final_test/report.json").read_text())
        summary = report.get("summary", {})
        if report.get("status") != "passed" or report.get("dataset_seed") != 2026111901 or summary.get("instances") != 100:
            raise ValueError(f"incomplete final report: {seed}")
        if summary.get("hard_violations") or summary.get("unfulfilled") or summary.get("all_trips_at_least_four") is not True:
            raise ValueError(f"invalid final routes: {seed}")
        reports.append(report)
    completed = np.array([[row["audit"]["completed"] for row in report["rows"]] for report in reports], dtype=float)
    objective = np.array([[row["cost"]["objective"] for row in report["rows"]] for report in reports], dtype=float)
    result = {
        "status": "completed",
        "claim_boundary": "fine-tuning-seed variability conditional on one fixed legacy source checkpoint",
        "experimental_unit": "100 paired N100 instances; seeds are repeated adaptations, not independent instances",
        "per_seed": [
            {"seed": seed, "service_rate": float(completed[i].mean()/100.0), "mean_objective": float(objective[i].mean())}
            for i, seed in enumerate(SEEDS)
        ],
        "seed_averaged_within_instance": {
            "mean_service_rate": float(completed.mean()/100.0),
            "mean_objective": float(objective.mean()),
            "between_seed_service_rate_sd": float((completed.mean(axis=1)/100.0).std(ddof=1)),
            "between_seed_objective_sd": float(objective.mean(axis=1).std(ddof=1)),
        },
        "hard_violations": 0,
        "unfulfilled": 0,
        "all_trips_at_least_four": True
    }
    (root / "FORMAL_FINAL_SUMMARY.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
