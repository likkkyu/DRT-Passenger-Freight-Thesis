"""Independent raw-log/statistical verification of the D2 component ablation."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np

from analyze_dynamic_insertion_metrics import reconstruct


HERE = Path(__file__).resolve().parent
FOLDERS = {
    "D1_SP": "dynamic_d2_component_ablation_d1_sp_v1",
    "D2_SP": "dynamic_d2_component_ablation_d2_sp_v2_corrected",
    "D2_MP2": "dynamic_d2_component_ablation_d2_mp2_v2_corrected",
    "D2_MP4": "dynamic_d2_component_ablation_d2_mp4_v2_corrected",
}
ANALYSIS = HERE / "dynamic_d2_component_ablation_analysis_v1.json"
OUTPUT = HERE / "dynamic_d2_component_ablation_verification_v1.json"
SEED = 20261114
DRAWS = 10_000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(folder):
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def interval(values, label):
    values = np.asarray(values, dtype=float)
    token = hashlib.sha256(f"{SEED}:{label}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(token[:8], "little"))
    sampled = values[rng.integers(0, len(values), size=(DRAWS, len(values)))]
    return [float(item) for item in np.percentile(sampled.mean(axis=1), [2.5, 97.5])]


def main():
    archived = json.loads(ANALYSIS.read_text())
    loaded = {}
    case_hashes = set()
    row_hashes = {}
    for arm, name in FOLDERS.items():
        folder = HERE / name
        data = rows(folder)
        if len(data) != 16:
            raise RuntimeError(f"wrong row count for {arm}")
        data.sort(key=lambda item: item["instance"])
        if [item["instance"] for item in data] != list(range(16)):
            raise RuntimeError(f"wrong instances for {arm}")
        loaded[arm] = data
        case_hashes.add(digest(folder / "cases.pt"))
        row_hashes[arm] = digest(folder / "rows.jsonl")
    if len(case_hashes) != 1:
        raise RuntimeError("case hashes differ")

    metrics = {arm: [] for arm in FOLDERS}
    for index in range(16):
        external = set()
        for arm in FOLDERS:
            row = loaded[arm][index]
            external.add(json.dumps((row["releases"], row["answer_deadlines"],
                                     row["reservation_orders"]), sort_keys=True))
            rebuilt, _ = reconstruct(row)
            metrics[arm].append({
                "dynamic_completed": rebuilt["dynamic_completed"],
                "active_trip_insertions": rebuilt["active_trip_insertions"],
            })
        if len(external) != 1:
            raise RuntimeError(f"external mismatch at {index}")

    definitions = {
        "D2_SP_minus_D1_SP": ("D2_SP", "D1_SP"),
        "D2_MP4_minus_D2_SP": ("D2_MP4", "D2_SP"),
        "D2_MP4_minus_D1_SP": ("D2_MP4", "D1_SP"),
    }
    verified = {}
    for contrast, (left, right) in definitions.items():
        verified[contrast] = {}
        for metric in ("dynamic_completed", "active_trip_insertions"):
            values = [a[metric] - b[metric]
                      for a, b in zip(metrics[left], metrics[right])]
            calculated = {
                "mean_difference": float(statistics.mean(values)),
                "pointwise_bootstrap_95_interval": interval(
                    values, f"{contrast}:{metric}"),
            }
            expected = archived["contrasts"][contrast][metric]
            if calculated != {
                    "mean_difference": expected["mean_difference"],
                    "pointwise_bootstrap_95_interval":
                        expected["pointwise_bootstrap_95_interval"]}:
                raise RuntimeError(f"statistical mismatch: {contrast} {metric}")
            verified[contrast][metric] = calculated

    result = {
        "status": "passed",
        "analysis_imported": False,
        "raw_event_reconstruction": True,
        "rows_verified": 64,
        "common_cases_verified": True,
        "external_inputs_verified": True,
        "case_sha256": next(iter(case_hashes)),
        "row_sha256": row_hashes,
        "bootstrap_seed": SEED,
        "bootstrap_draws": DRAWS,
        "primary_statistics": verified,
    }
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({
        "status": result["status"], "output": str(OUTPUT),
        "sha256": digest(OUTPUT), "rows_verified": result["rows_verified"],
        "primary_statistics": verified,
    }, indent=2))


if __name__ == "__main__":
    main()

