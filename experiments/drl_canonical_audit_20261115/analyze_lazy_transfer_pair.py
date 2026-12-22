"""Paired instance-level analysis for the bounded lazy-v4 transfer diagnostic."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy import stats


def load(path: Path) -> dict:
    report = json.loads(path.read_text())
    if report.get("status") != "passed" or len(report.get("rows", [])) != 64:
        raise ValueError(f"incomplete report: {path}")
    return report


def bootstrap_mean_ci(values: np.ndarray, seed: int = 20261116) -> list[float]:
    rng = np.random.default_rng(seed)
    draws = values[rng.integers(0, len(values), size=(20000, len(values)))].mean(axis=1)
    return [float(x) for x in np.quantile(draws, [0.025, 0.975])]


def paired(candidate: dict, reference: dict, label: str) -> dict:
    crows = sorted(candidate["rows"], key=lambda row: row["instance"])
    rrows = sorted(reference["rows"], key=lambda row: row["instance"])
    if [r["instance"] for r in crows] != [r["instance"] for r in rrows]:
        raise ValueError("instance alignment mismatch")
    completed_delta = np.array(
        [c["audit"]["completed"] - r["audit"]["completed"] for c, r in zip(crows, rrows)],
        dtype=float,
    )
    objective_gain = np.array(
        [r["cost"]["objective"] - c["cost"]["objective"] for c, r in zip(crows, rrows)],
        dtype=float,
    )

    def summary(values: np.ndarray) -> dict:
        nonzero = values[values != 0]
        wilcoxon = stats.wilcoxon(nonzero, alternative="two-sided") if len(nonzero) else None
        return {
            "mean": float(values.mean()),
            "median": float(np.median(values)),
            "std": float(values.std(ddof=1)),
            "paired_bootstrap_95pct_ci_mean": bootstrap_mean_ci(values),
            "improved": int((values > 0).sum()),
            "tied": int((values == 0).sum()),
            "worsened": int((values < 0).sum()),
            "wilcoxon_statistic": float(wilcoxon.statistic) if wilcoxon else None,
            "wilcoxon_two_sided_p": float(wilcoxon.pvalue) if wilcoxon else None,
        }

    return {
        "label": label,
        "experimental_unit": "N100 instance (n=64 paired instances)",
        "completed_orders_delta_candidate_minus_reference": summary(completed_delta),
        "objective_gain_reference_minus_candidate": summary(objective_gain),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fine-tuned", required=True)
    parser.add_argument("--legacy", required=True)
    parser.add_argument("--scratch", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    fine = load(Path(args.fine_tuned))
    legacy = load(Path(args.legacy))
    scratch = load(Path(args.scratch))
    for report in (legacy, scratch):
        if report["dataset_seed"] != fine["dataset_seed"] or report["samples"] != fine["samples"]:
            raise ValueError("reports do not share the fixed test protocol")
    result = {
        "status": "completed",
        "scope": "single-training-seed bounded diagnostic; not formal multi-seed inference",
        "dataset_seed": fine["dataset_seed"],
        "instances": fine["samples"],
        "comparisons": [
            paired(fine, legacy, "fine_tuned_vs_legacy_transfer_source"),
            paired(fine, scratch, "fine_tuned_vs_from_scratch_stage_a"),
        ],
    }
    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
