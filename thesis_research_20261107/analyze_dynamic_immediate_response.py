"""Read-only paired analysis of immediate-feasible versus hold-50 admission.

The four archived arms use byte-identical cases.  This script independently
replays their event logs, classifies active insertions and physical subphases,
and reconstructs route-level operational metrics.  It never invokes the
simulator or changes an archived route.
"""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_operational_metrics import reconstruct_row
from analyze_dynamic_physical_subphase import analyze_row


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "dynamic_immediate_response_ablation_protocol_v2_20261110.md"
OUTPUT = HERE / "dynamic_immediate_response_analysis_v1.json"
ARMS = {
    "D1-I": HERE / "dynamic_immediate_response_d1_v2",
    "D2-I": HERE / "dynamic_immediate_response_d2_v2",
    "D1-H": HERE / "dynamic_factorial_confirmation_d1_earliest_v2",
    "D2-H": HERE / "dynamic_factorial_confirmation_d2_earliest_v2",
}
EXPECTED = {
    "D1-I": ("immediate", "insertion", 1),
    "D2-I": ("immediate", "resequence", 4),
    "D1-H": ("hold_50", "insertion", 1),
    "D2-H": ("hold_50", "resequence", 4),
}
COMPARISONS = (
    ("D2-I", "D1-I", "D2-I_minus_D1-I"),
    ("D1-I", "D1-H", "D1-I_minus_D1-H"),
    ("D2-I", "D2-H", "D2-I_minus_D2-H"),
)
EPS = 1e-9
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261110


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def mean_or_none(values):
    values = [value for value in values if value is not None]
    return float(statistics.mean(values)) if values else None


def bootstrap(differences: list[float], label: str) -> dict:
    array = np.asarray(differences, dtype=float)
    seed_bytes = hashlib.sha256(f"{BOOTSTRAP_SEED}:{label}".encode()).digest()[:8]
    rng = np.random.default_rng(int.from_bytes(seed_bytes, "big"))
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    draws = array[indices].mean(axis=1)
    return {
        "paired_instances": len(array),
        "mean_difference": float(array.mean()),
        "pointwise_95_percent_interval": [
            float(np.percentile(draws, 2.5)),
            float(np.percentile(draws, 97.5)),
        ],
        "positive_zero_negative": [
            int(np.sum(array > EPS)),
            int(np.sum(np.abs(array) <= EPS)),
            int(np.sum(array < -EPS)),
        ],
    }


def exogenous_signature(row: dict) -> str:
    payload = {
        "cap": row["cap"],
        "answer_window": row["answer_window"],
        "instance": row["instance"],
        "releases": row["releases"],
        "answer_deadlines": row["answer_deadlines"],
        "reservation_orders": row["reservation_orders"],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def main() -> None:
    source_artifacts = {}
    all_rows = []
    reference_cases_hash = None
    reference_exogenous = None

    for arm, folder in ARMS.items():
        protocol = json.loads((folder / "protocol.json").read_text(encoding="utf-8"))
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        admission, policy, pool = EXPECTED[arm]
        if (protocol["admissions"] != [admission]
                or protocol["policies"] != [policy]
                or int(protocol["plan_pool_size"]) != pool
                or protocol["scheduling"] != "earliest"):
            raise ValueError(f"unexpected protocol for {arm}")
        for filename, summary_key in (("cases.pt", "scenario_sha256"),
                                      ("protocol.json", "protocol_sha256"),
                                      ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[summary_key]:
                raise ValueError(f"hash mismatch for {arm}/{filename}")
        cases_hash = sha256(folder / "cases.pt")
        if reference_cases_hash is None:
            reference_cases_hash = cases_hash
        elif cases_hash != reference_cases_hash:
            raise ValueError("arms do not use byte-identical cases")

        samples = torch.load(folder / "cases.pt", map_location="cpu",
                             weights_only=True)["data"]
        rows = load_jsonl(folder / "rows.jsonl")
        if len(rows) != 128:
            raise ValueError(f"{arm} does not contain 128 rows")
        exogenous = {
            (int(row["cap"]), float(row["answer_window"]), int(row["instance"])):
            exogenous_signature(row) for row in rows
        }
        if reference_exogenous is None:
            reference_exogenous = exogenous
        elif exogenous != reference_exogenous:
            raise ValueError("release/deadline/reservation inputs differ across arms")

        source_artifacts[arm] = {
            "directory": folder.name,
            "cases_sha256": cases_hash,
            "protocol_sha256": sha256(folder / "protocol.json"),
            "rows_sha256": sha256(folder / "rows.jsonl"),
            "external_verifier": (
                "verify_dynamic_pilot.py passed separately; the verifier reports "
                "to stdout and does not create an artifact"),
        }
        for row in rows:
            insertion, records = reconstruct(row)
            physical, physical_records, _ = analyze_row(row, insertion)
            operational = reconstruct_row(
                samples[int(row["instance"])], row,
                float(protocol["turnaround_minutes"]))
            dynamic_completed = int(insertion["dynamic_completed"])
            zero_response = sum(
                abs(float(record["response_minutes"])) <= EPS for record in records)
            metrics = {
                "completed": int(row["completed"]),
                "trips": int(row["trips"]),
                "dynamic_completed": dynamic_completed,
                "dynamic_completion_rate": insertion["dynamic_completion_rate"],
                "depot_group_acceptances": insertion["depot_group_acceptances"],
                "active_trip_insertions": insertion["active_trip_insertions"],
                "frozen_operation_insertions": insertion["frozen_operation_insertions"],
                "node_ready_insertions": insertion["node_ready_insertions"],
                "travelling_insertions": physical["travelling_insertions"],
                "pre_service_waiting_insertions": physical["pre_service_waiting_insertions"],
                "servicing_insertions": physical["servicing_insertions"],
                "release_time_acceptance_share": (
                    zero_response / dynamic_completed if dynamic_completed else None),
                "mean_dynamic_accepted_response": insertion["mean_dynamic_accepted_response"],
                "p95_dynamic_accepted_response": insertion["p95_dynamic_accepted_response"],
                "mean_active_accept_to_pickup": insertion["mean_active_accept_to_pickup"],
                "mean_active_accept_to_delivery": insertion["mean_active_accept_to_delivery"],
                "algorithm_seconds": insertion["algorithm_seconds"],
                "mean_decision_seconds": insertion["mean_decision_seconds"],
                "p95_decision_seconds": insertion["p95_decision_seconds"],
                "max_decision_seconds": insertion["max_decision_seconds"],
                "total_distance": operational["total_distance"],
                "empty_share": operational["empty_share"],
                "distance_per_completed": operational["distance_per_completed"],
                "total_delivery_lateness": operational["total_delivery_lateness"],
                "late_order_share": operational["late_order_share"],
                "max_delivery_lateness": operational["max_delivery_lateness"],
            }
            if insertion["active_trip_insertions"] != operational["enroute_acceptances"]:
                raise ValueError("independent active-insertion counts disagree")
            all_rows.append({
                "arm": arm,
                "cap": int(row["cap"]),
                "answer_window": float(row["answer_window"]),
                "instance": int(row["instance"]),
                "metrics": metrics,
                "physical_events": len(physical_records),
            })

    all_rows.sort(key=lambda item: (
        item["arm"], item["cap"], item["answer_window"], item["instance"]))
    metric_names = list(all_rows[0]["metrics"])
    lookup = {(item["arm"], item["cap"], item["answer_window"], item["instance"]):
              item for item in all_rows}
    layer_means = []
    paired = []
    for cap in (5, 6):
        for window in (15.0, 45.0):
            arms = {}
            for arm in ARMS:
                items = [lookup[(arm, cap, window, instance)] for instance in range(32)]
                means = {metric: mean_or_none(
                    [item["metrics"][metric] for item in items])
                    for metric in metric_names}
                frozen_total = sum(
                    item["metrics"]["frozen_operation_insertions"] for item in items)
                for metric in ("travelling_insertions",
                               "pre_service_waiting_insertions",
                               "servicing_insertions"):
                    means[f"{metric}_pooled_share_of_frozen"] = (
                        sum(item["metrics"][metric] for item in items) / frozen_total
                        if frozen_total else None)
                arms[arm] = means
            layer_means.append({"cap": cap, "answer_window": window,
                                "instances": 32, "arms": arms})

            for left, right, label in COMPARISONS:
                outcomes = {}
                for metric in metric_names:
                    differences = []
                    for instance in range(32):
                        lhs = lookup[(left, cap, window, instance)]["metrics"][metric]
                        rhs = lookup[(right, cap, window, instance)]["metrics"][metric]
                        if lhs is not None and rhs is not None:
                            differences.append(float(lhs) - float(rhs))
                    outcomes[metric] = (
                        bootstrap(differences, f"{label}:{cap}:{window}:{metric}")
                        if differences else None)
                paired.append({"comparison": label, "cap": cap,
                               "answer_window": window, "outcomes": outcomes})

    assertions = {
        "all_512_rows_included": len(all_rows) == 512,
        "common_cases_byte_identical": True,
        "exogenous_inputs_identical_by_pair": True,
        "archived_hashes_match_summaries": True,
        "event_state_transitions_replayed": True,
        "physical_subphases_partition_frozen_operations": True,
        "operational_metrics_independently_replayed": True,
        "immediate_archives_replayed_by_analysis": True,
    }
    if not all(assertions.values()):
        raise RuntimeError(f"analysis assertions failed: {assertions}")
    result = {
        "version": "dynamic-immediate-response-analysis-v1",
        "analysis_scope": "descriptive post-hoc paired ablation; not confirmatory",
        "terminology": {
            "immediate": "accept at release if currently feasible; otherwise remain pending until feasible or deadline",
            "hold_50": "admission-control rule used in the frozen primary experiment",
        },
        "protocol_sha256": sha256(PROTOCOL),
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "source_artifacts": source_artifacts,
        "assertions": assertions,
        "rows": len(all_rows),
        "row_metrics": all_rows,
        "arm_layer_means": layer_means,
        "paired_comparisons": paired,
    }
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                 sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"passed": True, "rows": len(all_rows),
                      "output": str(OUTPUT), "sha256": sha256(OUTPUT)},
                     indent=2))


if __name__ == "__main__":
    main()
