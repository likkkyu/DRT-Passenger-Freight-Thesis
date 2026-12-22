"""External paired analysis for the full commitment-budget frontier."""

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
OUTPUT = HERE / "dynamic_commitment_budget_external_analysis_v1.json"
ARMS = {
    "B0": (HERE / "dynamic_commitment_budget_external_b00_v1", 0.0),
    "B5": (HERE / "dynamic_commitment_budget_external_b05_v1", 5.0),
    "B10": (HERE / "dynamic_commitment_budget_external_b10_v1", 10.0),
    "B15": (HERE / "dynamic_commitment_budget_external_b15_v1", 15.0),
    "B20": (HERE / "dynamic_commitment_budget_external_b20_v1", 20.0),
    "B25": (HERE / "dynamic_commitment_budget_external_b25_v1", 25.0),
    "B30": (HERE / "dynamic_commitment_budget_external_b30_v1", 30.0),
    "Binf": (HERE / "dynamic_commitment_budget_external_inf_v1", None),
}
FINITE = ("B0", "B5", "B10", "B15", "B20", "B25", "B30")
TOLERANCE = 0.006
EPS = 1e-9
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261111


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def distribution(values: list[float]) -> dict:
    positive = [value for value in values if value > EPS]
    return {
        "realizations": len(values), "positive_count": len(positive),
        "positive_share": len(positive) / len(values) if values else 0.0,
        "positive_mean": float(statistics.mean(positive)) if positive else 0.0,
        "positive_p50": float(np.percentile(positive, 50)) if positive else 0.0,
        "positive_p95": float(np.percentile(positive, 95)) if positive else 0.0,
        "maximum": max(values, default=0.0),
    }


def bootstrap(values: list[float], label: str) -> dict:
    array = np.asarray(values, dtype=float)
    seed = int.from_bytes(hashlib.sha256(
        f"{BOOTSTRAP_SEED}:{label}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    draws = array[indices].mean(axis=1)
    return {
        "paired_instances": len(values),
        "differences": [float(value) for value in values],
        "mean_difference": float(array.mean()),
        "pointwise_95_percent_interval": [
            float(np.percentile(draws, 2.5)),
            float(np.percentile(draws, 97.5)),
        ],
        "positive_zero_negative": [
            int(np.sum(array > EPS)), int(np.sum(np.abs(array) <= EPS)),
            int(np.sum(array < -EPS)),
        ],
    }


def main() -> None:
    common_case_hash = None
    common_exogenous = None
    artifacts = {}
    arms = {}
    per_instance = {}
    for arm, (folder, budget) in ARMS.items():
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        rows = sorted(load_rows(folder), key=lambda row: int(row["instance"]))
        if len(rows) != 16:
            raise ValueError(f"{arm} must contain 16 rows")
        guarded = budget is not None
        if bool(protocol.get("commitment_guard", False)) != guarded:
            raise ValueError(f"guard flag mismatch {arm}")
        if guarded and (abs(float(protocol["commitment_budget_minutes"]) - budget) > EPS
                        or abs(float(protocol["commitment_tolerance_minutes"])
                               - TOLERANCE) > EPS):
            raise ValueError(f"budget/tolerance mismatch {arm}")
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise ValueError(f"hash mismatch {arm}/{filename}")
        case_hash = sha256(folder / "cases.pt")
        if common_case_hash is None:
            common_case_hash = case_hash
        elif case_hash != common_case_hash:
            raise ValueError("cases are not byte-identical")
        exogenous = [{
            "instance": row["instance"], "releases": row["releases"],
            "answer_deadlines": row["answer_deadlines"],
            "reservation_orders": row["reservation_orders"],
        } for row in rows]
        if common_exogenous is None:
            common_exogenous = exogenous
        elif exogenous != common_exogenous:
            raise ValueError("exogenous inputs differ")

        samples = torch.load(folder / "cases.pt", map_location="cpu",
                             weights_only=True)["data"]
        items = []
        pickup_changes = []
        delivery_changes = []
        guard_rows = []
        for row in rows:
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
                "trips": float(row["trips"]),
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
            items.append({"instance": int(row["instance"]), "metrics": metrics})
            pickup_changes.extend(
                float(event["change_from_first_promise"])
                for event in row["commitment_trace"]
                if event["event"] == "service_realized"
                and event["metric"] == "pickup_start")
            delivery_changes.extend(
                float(event["change_from_first_promise"])
                for event in row["commitment_trace"]
                if event["event"] == "service_realized"
                and event["metric"] == "delivery_arrival")
            if guarded:
                guard_rows.append(row["commitment_guard_stats"])
        means = {metric: float(statistics.mean(
            item["metrics"][metric] for item in items))
            for metric in items[0]["metrics"]}
        allowed = None if budget is None else budget + TOLERANCE
        promise = {
            "pickup": distribution(pickup_changes),
            "delivery": distribution(delivery_changes),
            "allowed_adverse_shift_minutes": allowed,
            "pickup_above_allowed": None if allowed is None else sum(
                value > allowed + EPS for value in pickup_changes),
            "delivery_above_allowed": None if allowed is None else sum(
                value > allowed + EPS for value in delivery_changes),
        }
        result = {"budget_minutes": budget, "means": means, "promise": promise}
        if guarded:
            keys = guard_rows[0]
            totals = {key: sum(int(row[key]) for row in guard_rows) for key in keys}
            totals["filter_share"] = (
                totals["candidates_filtered"] / totals["candidates_checked"])
            result["guard_attempt_counts"] = totals
        arms[arm] = result
        per_instance[arm] = items
        artifacts[arm] = {
            "folder": folder.name, "cases_sha256": case_hash,
            "protocol_sha256": sha256(folder / "protocol.json"),
            "rows_sha256": sha256(folder / "rows.jsonl"),
        }

    metric_names = list(per_instance["B0"][0]["metrics"])
    paired = {}
    for arm in FINITE:
        paired[arm] = {}
        for reference in ("B0", "Binf"):
            if arm == reference:
                continue
            label = f"{arm}_minus_{reference}"
            paired[arm][label] = {}
            for metric in metric_names:
                values = [
                    per_instance[arm][i]["metrics"][metric]
                    - per_instance[reference][i]["metrics"][metric]
                    for i in range(16)
                ]
                paired[arm][label][metric] = bootstrap(
                    values, f"{arm}:{reference}:{metric}")

    active_zero = arms["B0"]["means"]["active_trip_insertions"]
    active_inf = arms["Binf"]["means"]["active_trip_insertions"]
    active_gap = active_inf - active_zero
    completed_inf = arms["Binf"]["means"]["completed"]
    external_gates = {}
    for arm in ("B5", "B10", "B15", "B20", "B25", "B30"):
        recovery = ((arms[arm]["means"]["active_trip_insertions"] - active_zero)
                    / active_gap if active_gap > EPS else None)
        loss = completed_inf - arms[arm]["means"]["completed"]
        external_gates[arm] = {
            "active_insertion_recovery_fraction": recovery,
            "completion_loss_vs_unbounded": loss,
            "zero_budget_violations": (
                arms[arm]["promise"]["pickup_above_allowed"] == 0
                and arms[arm]["promise"]["delivery_above_allowed"] == 0),
            "maximum_decision_seconds": max(
                item["metrics"]["max_decision_seconds"]
                for item in per_instance[arm]),
        }
        external_gates[arm]["passes_external_transfer_gate"] = (
            external_gates[arm]["zero_budget_violations"]
            and recovery is not None and recovery >= 0.5 - EPS
            and loss <= 1.0 + EPS)

    output = {
        "status": "completed", "cases": 16,
        "numerical_tolerance_minutes": TOLERANCE,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "source_artifacts": artifacts, "arms": arms,
        "per_instance": per_instance, "paired": paired,
        "external_transfer_gates": external_gates,
        "assertions": {
            "all_128_rows_included": sum(len(x) for x in per_instance.values()) == 128,
            "all_arms_use_byte_identical_cases": True,
            "all_exogenous_inputs_identical": True,
            "all_archived_hashes_match": True,
            "all_active_insertion_reconstructions_agree": True,
            "all_finite_arms_zero_budget_violations": all(
                arms[arm]["promise"]["pickup_above_allowed"] == 0
                and arms[arm]["promise"]["delivery_above_allowed"] == 0
                for arm in FINITE),
            "at_least_one_finite_budget_passes_external_transfer_gate": any(
                gate["passes_external_transfer_gate"]
                for gate in external_gates.values()),
        },
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": "completed", "output": str(OUTPUT), "sha256": sha256(OUTPUT),
        "assertions": output["assertions"],
        "frontier": [{
            "arm": arm, "budget": arms[arm]["budget_minutes"],
            "completed": arms[arm]["means"]["completed"],
            "dynamic_completed": arms[arm]["means"]["dynamic_completed"],
            "active_insertions": arms[arm]["means"]["active_trip_insertions"],
            "delivery_positive_p95": arms[arm]["promise"]["delivery"]["positive_p95"],
        } for arm in [*FINITE, "Binf"]],
        "external_transfer_gates": external_gates,
    }, indent=2))


if __name__ == "__main__":
    main()
