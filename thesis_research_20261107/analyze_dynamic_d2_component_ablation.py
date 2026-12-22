"""Analyze the frozen D2 component ablation on common N50 instances."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np

from analyze_dynamic_insertion_metrics import reconstruct


HERE = Path(__file__).resolve().parent
ARMS = {
    "D1_SP": HERE / "dynamic_d2_component_ablation_d1_sp_v1",
    "D2_SP": HERE / "dynamic_d2_component_ablation_d2_sp_v2_corrected",
    "D2_MP2": HERE / "dynamic_d2_component_ablation_d2_mp2_v2_corrected",
    "D2_MP4": HERE / "dynamic_d2_component_ablation_d2_mp4_v2_corrected",
}
OUTPUT = HERE / "dynamic_d2_component_ablation_analysis_v1.json"
BOOTSTRAP_SEED = 20261114
BOOTSTRAP_DRAWS = 10_000
EPS = 1e-9


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def bootstrap_interval(values, label):
    array = np.asarray(values, dtype=float)
    digest = hashlib.sha256(f"{BOOTSTRAP_SEED}:{label}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    means = array[indices].mean(axis=1)
    return [float(value) for value in np.percentile(means, [2.5, 97.5])]


def paired(left, right, metric, label):
    values = [float(a[metric]) - float(b[metric]) for a, b in zip(left, right)]
    positive = sum(value > EPS for value in values)
    negative = sum(value < -EPS for value in values)
    return {
        "metric": metric,
        "paired_differences": values,
        "mean_difference": float(statistics.mean(values)),
        "pointwise_bootstrap_95_interval": bootstrap_interval(values, label),
        "positive_zero_negative": [positive, len(values) - positive - negative,
                                   negative],
    }


def main():
    protocols = {}
    summaries = {}
    keyed = {}
    source_artifacts = {}
    for arm, folder in ARMS.items():
        protocol = load_json(folder / "protocol.json")
        summary = load_json(folder / "summary.json")
        rows = load_jsonl(folder / "rows.jsonl")
        if len(rows) != 16 or summary.get("independently_audited") != 16:
            raise RuntimeError(f"{arm} does not contain 16 audited rows")
        row_map = {int(row["instance"]): row for row in rows}
        if set(row_map) != set(range(16)):
            raise RuntimeError(f"{arm} instance keys are incomplete")
        protocols[arm] = protocol
        summaries[arm] = summary
        keyed[arm] = row_map
        source_artifacts[arm] = {
            "folder": folder.name,
            "cases_sha256": sha(folder / "cases.pt"),
            "rows_sha256": sha(folder / "rows.jsonl"),
            "protocol_sha256": sha(folder / "protocol.json"),
        }

    case_hashes = {item["cases_sha256"] for item in source_artifacts.values()}
    if len(case_hashes) != 1:
        raise RuntimeError("arms do not share byte-identical cases")

    expected = {
        "D1_SP": ("insertion", 1),
        "D2_SP": ("resequence", 1),
        "D2_MP2": ("resequence", 2),
        "D2_MP4": ("resequence", 4),
    }
    row_metrics = {arm: [] for arm in ARMS}
    for instance in range(16):
        external = []
        for arm in ARMS:
            row = keyed[arm][instance]
            policy, pool = expected[arm]
            if row["policy"] != policy or int(row["plan_pool_size"]) != pool:
                raise RuntimeError(f"{arm} policy/pool mismatch")
            external.append(json.dumps({
                "releases": row["releases"],
                "answer_deadlines": row["answer_deadlines"],
                "reservation_orders": row["reservation_orders"],
            }, sort_keys=True))
            metrics, _ = reconstruct(row)
            metrics.update({
                "completed": int(row["completed"]),
                "passenger_completed": int(row["passenger_completed"]),
                "cargo_completed": int(row["cargo_completed"]),
                "trips": int(row["trips"]),
            })
            row_metrics[arm].append(metrics)
        if len(set(external)) != 1:
            raise RuntimeError(f"external inputs differ at instance {instance}")

    metric_names = (
        "dynamic_completed", "active_trip_insertions",
        "frozen_operation_insertions", "node_ready_insertions", "completed",
        "passenger_completed", "cargo_completed", "trips",
        "algorithm_seconds", "mean_decision_seconds", "p95_decision_seconds",
        "max_decision_seconds", "mean_plan_pool", "full_plan_pool_share",
    )
    arm_means = {}
    for arm, rows in row_metrics.items():
        arm_means[arm] = {}
        for metric in metric_names:
            values = [row[metric] for row in rows if row[metric] is not None]
            arm_means[arm][metric] = (float(statistics.mean(values))
                                             if values else None)
        arm_means[arm]["maximum_single_decision_seconds"] = max(
            row["max_decision_seconds"] for row in rows)

    definitions = {
        "D2_SP_minus_D1_SP": ("D2_SP", "D1_SP"),
        "D2_MP4_minus_D2_SP": ("D2_MP4", "D2_SP"),
        "D2_MP4_minus_D1_SP": ("D2_MP4", "D1_SP"),
        "D2_MP2_minus_D2_SP_descriptive": ("D2_MP2", "D2_SP"),
        "D2_MP4_minus_D2_MP2_descriptive": ("D2_MP4", "D2_MP2"),
    }
    contrasts = {}
    contrast_metrics = (
        "dynamic_completed", "active_trip_insertions",
        "frozen_operation_insertions", "node_ready_insertions", "completed",
        "passenger_completed", "cargo_completed", "trips",
        "algorithm_seconds", "max_decision_seconds",
    )
    for name, (left, right) in definitions.items():
        contrasts[name] = {
            metric: paired(row_metrics[left], row_metrics[right], metric,
                           f"{name}:{metric}")
            for metric in contrast_metrics
        }

    result = {
        "status": "completed",
        "protocol": "dynamic_d2_component_ablation_protocol_20261112.md",
        "scope": ("Frozen deterministic N50 component ablation; pointwise paired "
                  "intervals, not a new cross-setting confirmation."),
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "common_cases_verified": True,
        "external_inputs_verified": True,
        "independently_audited_rows": 64,
        "case_sha256": next(iter(case_hashes)),
        "source_artifacts": source_artifacts,
        "arm_means": arm_means,
        "contrasts": contrasts,
        "interpretation": {
            "resequence_component": "D2_SP_minus_D1_SP",
            "multip_plan_background_component": "D2_MP4_minus_D2_SP",
            "complete_bundle": "D2_MP4_minus_D1_SP",
            "pool2_is_descriptive_only": True,
            "pointwise_intervals_uncorrected": True,
        },
    }
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True),
                      encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "output": str(OUTPUT),
        "sha256": sha(OUTPUT),
        "arm_means": {
            arm: {metric: values[metric] for metric in
                  ("dynamic_completed", "active_trip_insertions", "completed",
                   "maximum_single_decision_seconds")}
            for arm, values in arm_means.items()
        },
        "primary": {
            name: {metric: contrasts[name][metric] for metric in
                   ("dynamic_completed", "active_trip_insertions")}
            for name in ("D2_SP_minus_D1_SP", "D2_MP4_minus_D2_SP",
                         "D2_MP4_minus_D1_SP")
        },
    }, indent=2))


if __name__ == "__main__":
    main()

