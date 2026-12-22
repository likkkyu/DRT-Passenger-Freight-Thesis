"""Independent verifier for the 16-case commitment-budget frontier."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_commitment_budget_external_analysis_v1.json"
OUTPUT = HERE / "dynamic_commitment_budget_external_validation_v1.json"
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
EPS = 1e-9
TOLERANCE = 0.006
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261111


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def active_insertions(row: dict) -> int:
    started = set()
    count = 0
    for event in row["log"]:
        if event["event"] == "trip_start":
            started.add(int(event["trip"]))
        elif (event["event"] == "accept"
              and float(row["releases"][str(event["order"])]) > EPS
              and int(event["trip"]) in started):
            count += 1
    return count


def bootstrap(values: list[float], label: str) -> dict:
    array = np.asarray(values, dtype=float)
    seed = int.from_bytes(hashlib.sha256(
        f"{BOOTSTRAP_SEED}:{label}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    draws = array[indices].mean(axis=1)
    return {
        "paired_instances": len(values), "differences": values,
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
    analysis = json.loads(ANALYSIS.read_text())
    case_hash = None
    metrics = {}
    checked_services = 0
    for arm, (folder, budget) in ARMS.items():
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        arm_rows = sorted(rows(folder), key=lambda row: int(row["instance"]))
        if len(arm_rows) != 16:
            raise AssertionError(f"row count {arm}")
        current_hash = sha256(folder / "cases.pt")
        if case_hash is None:
            case_hash = current_hash
        elif current_hash != case_hash:
            raise AssertionError("cases differ")
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise AssertionError(f"hash mismatch {arm}/{filename}")
        if bool(protocol.get("commitment_guard", False)) != (budget is not None):
            raise AssertionError(f"guard mismatch {arm}")

        completed, dynamic, active = [], [], []
        maximum_decision = 0.0
        for row in arm_rows:
            delivered = [int(event["node"]) - 50 for event in row["log"]
                         if event["event"] == "service"
                         and int(event["node"]) > 50]
            if len(delivered) != int(row["completed"]):
                raise AssertionError(f"delivery mismatch {arm}")
            completed.append(float(len(delivered)))
            dynamic.append(float(sum(
                float(row["releases"][str(order)]) > EPS for order in delivered)))
            active.append(float(active_insertions(row)))
            maximum_decision = max(maximum_decision,
                                   float(row["max_decision_seconds"]))
            for event in row["commitment_trace"]:
                if event["event"] != "service_realized":
                    continue
                checked_services += 1
                if (budget is not None
                        and float(event["change_from_first_promise"])
                        > budget + TOLERANCE + EPS):
                    raise AssertionError(f"budget violation {arm}")
        metrics[arm] = {
            "completed_values": completed,
            "dynamic_completed_values": dynamic,
            "active_trip_insertions_values": active,
            "completed": statistics.mean(completed),
            "dynamic_completed": statistics.mean(dynamic),
            "active_trip_insertions": statistics.mean(active),
            "maximum_decision_seconds": maximum_decision,
        }
        for metric in ("completed", "dynamic_completed", "active_trip_insertions"):
            if abs(metrics[arm][metric] - analysis["arms"][arm]["means"][metric]) > EPS:
                raise AssertionError(f"mean mismatch {arm}/{metric}")

    checked_bootstraps = 0
    for arm in ("B5", "B10", "B15", "B20", "B25", "B30"):
        for reference in ("B0", "Binf"):
            label = f"{arm}_minus_{reference}"
            for metric in ("completed", "dynamic_completed", "active_trip_insertions"):
                values = [b - a for a, b in zip(
                    metrics[reference][f"{metric}_values"],
                    metrics[arm][f"{metric}_values"])]
                rebuilt = bootstrap(values, f"{arm}:{reference}:{metric}")
                if rebuilt != analysis["paired"][arm][label][metric]:
                    raise AssertionError(f"bootstrap mismatch {label}/{metric}")
                checked_bootstraps += 1

    active_gap = (metrics["Binf"]["active_trip_insertions"]
                  - metrics["B0"]["active_trip_insertions"])
    gates = {}
    for arm in ("B5", "B10", "B15", "B20", "B25", "B30"):
        recovery = ((metrics[arm]["active_trip_insertions"]
                     - metrics["B0"]["active_trip_insertions"]) / active_gap)
        loss = metrics["Binf"]["completed"] - metrics[arm]["completed"]
        passed = recovery >= 0.5 - EPS and loss <= 1.0 + EPS
        gates[arm] = {"active_insertion_recovery_fraction": recovery,
                      "completion_loss_vs_unbounded": loss,
                      "passes_external_transfer_gate": passed}
        recorded = analysis["external_transfer_gates"][arm]
        for key, value in gates[arm].items():
            if isinstance(value, bool):
                if value != recorded[key]:
                    raise AssertionError(f"gate mismatch {arm}/{key}")
            elif abs(value - recorded[key]) > EPS:
                raise AssertionError(f"gate mismatch {arm}/{key}")

    output = {
        "passed": True, "checked_rows": 128,
        "checked_service_realizations": checked_services,
        "checked_bootstrap_estimands": checked_bootstraps,
        "cases_sha256": case_hash, "analysis_sha256": sha256(ANALYSIS),
        "independently_recomputed": metrics, "external_transfer_gates": gates,
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "checked_rows": 128,
                      "checked_service_realizations": checked_services,
                      "checked_bootstrap_estimands": checked_bootstraps,
                      "output": str(OUTPUT), "sha256": sha256(OUTPUT)}, indent=2))


if __name__ == "__main__":
    main()
