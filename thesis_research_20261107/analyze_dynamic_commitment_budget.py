"""Read-only analysis of the eight-arm commitment-budget frontier screen."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_operational_metrics import reconstruct_row


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "dynamic_commitment_budget_screen_analysis_v1.json"
ARMS = {
    "B0": (HERE / "dynamic_commitment_budget_screen_b00_v1", 0.0),
    "B5": (HERE / "dynamic_commitment_budget_screen_b05_v1", 5.0),
    "B10": (HERE / "dynamic_commitment_budget_screen_b10_v1", 10.0),
    "B15": (HERE / "dynamic_commitment_budget_screen_b15_v1", 15.0),
    "B20": (HERE / "dynamic_commitment_budget_screen_b20_v1", 20.0),
    "B25": (HERE / "dynamic_commitment_budget_screen_b25_v1", 25.0),
    "B30": (HERE / "dynamic_commitment_budget_screen_b30_v1", 30.0),
    "Binf": (HERE / "dynamic_commitment_budget_screen_inf_v1", None),
}
NUMERICAL_TOLERANCE = 0.006
EPS = 1e-9


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def distribution(values: list[float]) -> dict:
    positive = [value for value in values if value > EPS]
    return {
        "realizations": len(values),
        "positive_count": len(positive),
        "positive_share": len(positive) / len(values) if values else 0.0,
        "positive_mean": float(statistics.mean(positive)) if positive else 0.0,
        "positive_p50": float(np.percentile(positive, 50)) if positive else 0.0,
        "positive_p95": float(np.percentile(positive, 95)) if positive else 0.0,
        "maximum": max(values, default=0.0),
    }


def main() -> None:
    common_hash = None
    common_exogenous = None
    artifacts = {}
    arm_results = {}
    per_instance = {}
    for arm, (folder, budget) in ARMS.items():
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        arm_rows = sorted(rows(folder), key=lambda row: int(row["instance"]))
        if len(arm_rows) != 8:
            raise ValueError(f"{arm} must contain eight rows")
        expected_guard = budget is not None
        if bool(protocol.get("commitment_guard", False)) != expected_guard:
            raise ValueError(f"guard mismatch for {arm}")
        if expected_guard:
            if abs(float(protocol.get("commitment_budget_minutes")) - budget) > EPS:
                raise ValueError(f"budget mismatch for {arm}")
            if abs(float(protocol.get("commitment_tolerance_minutes"))
                   - NUMERICAL_TOLERANCE) > EPS:
                raise ValueError(f"numerical tolerance mismatch for {arm}")
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise ValueError(f"hash mismatch for {arm}/{filename}")
        case_hash = sha256(folder / "cases.pt")
        if common_hash is None:
            common_hash = case_hash
        elif case_hash != common_hash:
            raise ValueError("budget arms do not use byte-identical cases")
        exogenous = [{
            "instance": row["instance"], "releases": row["releases"],
            "answer_deadlines": row["answer_deadlines"],
            "reservation_orders": row["reservation_orders"],
        } for row in arm_rows]
        if common_exogenous is None:
            common_exogenous = exogenous
        elif exogenous != common_exogenous:
            raise ValueError("exogenous inputs differ across budget arms")
        samples = torch.load(folder / "cases.pt", map_location="cpu",
                             weights_only=True)["data"]
        items = []
        pickup_changes = []
        delivery_changes = []
        guard_stats = []
        for row in arm_rows:
            insertion, _ = reconstruct(row)
            operational = reconstruct_row(
                samples[int(row["instance"])], row,
                float(protocol["turnaround_minutes"]))
            if insertion["active_trip_insertions"] != operational["enroute_acceptances"]:
                raise ValueError("active insertion reconstructions disagree")
            metrics = {
                "completed": float(row["completed"]),
                "dynamic_completed": float(insertion["dynamic_completed"]),
                "active_trip_insertions": float(insertion["active_trip_insertions"]),
                "passenger_completed": float(row["passenger_completed"]),
                "cargo_completed": float(row["cargo_completed"]),
                "total_distance": float(operational["total_distance"]),
                "empty_distance": float(operational["empty_distance"]),
                "distance_per_completed": float(operational["distance_per_completed"]),
                "total_delivery_lateness": float(operational["total_delivery_lateness"]),
                "mean_answer_minutes": float(row["mean_answer_minutes"]),
                "mean_dynamic_accepted_response": float(
                    insertion["mean_dynamic_accepted_response"]),
                "algorithm_seconds": float(row["algorithm_seconds"]),
                "max_decision_seconds": float(row["max_decision_seconds"]),
            }
            row_pickup = [float(event["change_from_first_promise"])
                          for event in row["commitment_trace"]
                          if event["event"] == "service_realized"
                          and event["metric"] == "pickup_start"]
            row_delivery = [float(event["change_from_first_promise"])
                            for event in row["commitment_trace"]
                            if event["event"] == "service_realized"
                            and event["metric"] == "delivery_arrival"]
            pickup_changes.extend(row_pickup)
            delivery_changes.extend(row_delivery)
            items.append({"instance": int(row["instance"]), "metrics": metrics})
            if expected_guard:
                guard_stats.append(row["commitment_guard_stats"])

        means = {metric: float(statistics.mean(
            item["metrics"][metric] for item in items))
            for metric in items[0]["metrics"]}
        allowed = None if budget is None else budget + NUMERICAL_TOLERANCE
        promise = {
            "pickup": distribution(pickup_changes),
            "delivery": distribution(delivery_changes),
            "allowed_adverse_shift_minutes": allowed,
            "pickup_above_allowed": (None if allowed is None else sum(
                value > allowed + EPS for value in pickup_changes)),
            "delivery_above_allowed": (None if allowed is None else sum(
                value > allowed + EPS for value in delivery_changes)),
        }
        result = {"budget_minutes": budget, "means": means, "promise": promise}
        if expected_guard:
            keys = guard_stats[0]
            totals = {key: sum(int(row[key]) for row in guard_stats) for key in keys}
            totals["filter_share"] = (
                totals["candidates_filtered"] / totals["candidates_checked"])
            result["guard_attempt_counts"] = totals
        arm_results[arm] = result
        per_instance[arm] = items
        artifacts[arm] = {
            "folder": folder.name, "cases_sha256": case_hash,
            "protocol_sha256": sha256(folder / "protocol.json"),
            "rows_sha256": sha256(folder / "rows.jsonl"),
        }

    active_zero = arm_results["B0"]["means"]["active_trip_insertions"]
    active_inf = arm_results["Binf"]["means"]["active_trip_insertions"]
    active_gap = active_inf - active_zero
    completed_inf = arm_results["Binf"]["means"]["completed"]
    gates = {}
    for arm in ("B5", "B10", "B15", "B20", "B25", "B30"):
        result = arm_results[arm]
        recovery = ((result["means"]["active_trip_insertions"] - active_zero)
                    / active_gap if active_gap > EPS else None)
        completion_loss = completed_inf - result["means"]["completed"]
        gates[arm] = {
            "active_insertion_recovery_fraction": recovery,
            "completion_loss_vs_unbounded": completion_loss,
            "zero_budget_violations": (
                result["promise"]["pickup_above_allowed"] == 0
                and result["promise"]["delivery_above_allowed"] == 0),
            "maximum_decision_seconds": max(
                item["metrics"]["max_decision_seconds"]
                for item in per_instance[arm]),
        }
        gates[arm]["passes_external_validation_gate"] = (
            gates[arm]["zero_budget_violations"]
            and recovery is not None and recovery >= 0.5 - EPS
            and completion_loss <= 1.0 + EPS
            and gates[arm]["maximum_decision_seconds"] < 5.0)

    slopes = []
    finite = ["B0", "B5", "B10", "B15", "B20", "B25", "B30"]
    for left, right in zip(finite, finite[1:]):
        slopes.append({
            "from_budget": arm_results[left]["budget_minutes"],
            "to_budget": arm_results[right]["budget_minutes"],
            "dynamic_completed_change_per_five_minutes": (
                arm_results[right]["means"]["dynamic_completed"]
                - arm_results[left]["means"]["dynamic_completed"]),
            "active_insertion_change_per_five_minutes": (
                arm_results[right]["means"]["active_trip_insertions"]
                - arm_results[left]["means"]["active_trip_insertions"]),
        })

    output = {
        "status": "completed", "cases": 8,
        "numerical_tolerance_minutes": NUMERICAL_TOLERANCE,
        "source_artifacts": artifacts, "arms": arm_results,
        "per_instance": per_instance, "development_gates": gates,
        "local_frontier_slopes": slopes,
        "assertions": {
            "all_arms_use_byte_identical_cases": True,
            "all_exogenous_inputs_identical": True,
            "all_archived_hashes_match": True,
            "all_active_insertion_reconstructions_agree": True,
            "all_finite_arms_zero_budget_violations": all(
                arm_results[arm]["promise"]["pickup_above_allowed"] == 0
                and arm_results[arm]["promise"]["delivery_above_allowed"] == 0
                for arm in finite),
            "at_least_one_finite_budget_passes_gate": any(
                item["passes_external_validation_gate"] for item in gates.values()),
        },
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": "completed", "output": str(OUTPUT), "sha256": sha256(OUTPUT),
        "assertions": output["assertions"],
        "frontier": [{
            "arm": arm, "budget": arm_results[arm]["budget_minutes"],
            "completed": arm_results[arm]["means"]["completed"],
            "dynamic_completed": arm_results[arm]["means"]["dynamic_completed"],
            "active_insertions": arm_results[arm]["means"]["active_trip_insertions"],
            "delivery_positive_p95": arm_results[arm]["promise"]["delivery"]["positive_p95"],
        } for arm in [*finite, "Binf"]],
        "development_gates": gates,
    }, indent=2))


if __name__ == "__main__":
    main()
