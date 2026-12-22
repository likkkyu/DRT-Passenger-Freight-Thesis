"""Independent verifier for the commitment-budget frontier screen."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_commitment_budget_screen_analysis_v1.json"
OUTPUT = HERE / "dynamic_commitment_budget_screen_validation_v1.json"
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
EPS = 1e-9
TOLERANCE = 0.006


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def active_insertions(row: dict) -> int:
    started = set()
    result = 0
    for event in row["log"]:
        if event["event"] == "trip_start":
            started.add(int(event["trip"]))
        elif (event["event"] == "accept"
              and float(row["releases"][str(event["order"])]) > EPS
              and int(event["trip"]) in started):
            result += 1
    return result


def main() -> None:
    analysis = json.loads(ANALYSIS.read_text())
    case_hash = None
    recomputed = {}
    checked_services = 0
    for arm, (folder, budget) in ARMS.items():
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        rows = sorted(load_rows(folder), key=lambda row: int(row["instance"]))
        if len(rows) != 8:
            raise AssertionError(f"{arm} row count")
        current_case_hash = sha256(folder / "cases.pt")
        if case_hash is None:
            case_hash = current_case_hash
        elif current_case_hash != case_hash:
            raise AssertionError("cases are not byte-identical")
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise AssertionError(f"hash mismatch {arm}/{filename}")
        if bool(protocol.get("commitment_guard", False)) != (budget is not None):
            raise AssertionError(f"guard flag mismatch {arm}")
        if budget is not None and abs(
                float(protocol["commitment_budget_minutes"]) - budget) > EPS:
            raise AssertionError(f"budget mismatch {arm}")

        completed = []
        dynamic_completed = []
        active = []
        maximum_decision = 0.0
        for row in rows:
            deliveries = [int(event["node"]) - 50 for event in row["log"]
                          if event["event"] == "service"
                          and int(event["node"]) > 50]
            if len(deliveries) != int(row["completed"]):
                raise AssertionError(f"delivery count mismatch {arm}")
            completed.append(float(len(deliveries)))
            dynamic_completed.append(float(sum(
                float(row["releases"][str(order)]) > EPS for order in deliveries)))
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
        recomputed[arm] = {
            "completed": statistics.mean(completed),
            "dynamic_completed": statistics.mean(dynamic_completed),
            "active_trip_insertions": statistics.mean(active),
            "maximum_decision_seconds": maximum_decision,
        }
        for metric in ("completed", "dynamic_completed", "active_trip_insertions"):
            expected = analysis["arms"][arm]["means"][metric]
            if abs(recomputed[arm][metric] - expected) > EPS:
                raise AssertionError(f"mean mismatch {arm}/{metric}")

    active_gap = (recomputed["Binf"]["active_trip_insertions"]
                  - recomputed["B0"]["active_trip_insertions"])
    gates = {}
    for arm in ("B5", "B10", "B15", "B20", "B25", "B30"):
        recovery = ((recomputed[arm]["active_trip_insertions"]
                     - recomputed["B0"]["active_trip_insertions"]) / active_gap)
        loss = recomputed["Binf"]["completed"] - recomputed[arm]["completed"]
        passed = (recovery >= 0.5 - EPS and loss <= 1.0 + EPS
                  and recomputed[arm]["maximum_decision_seconds"] < 5.0)
        gates[arm] = {
            "active_insertion_recovery_fraction": recovery,
            "completion_loss_vs_unbounded": loss,
            "passes_external_validation_gate": passed,
        }
        recorded = analysis["development_gates"][arm]
        for key in gates[arm]:
            if (isinstance(gates[arm][key], bool)
                    and gates[arm][key] != recorded[key]):
                raise AssertionError(f"gate mismatch {arm}/{key}")
            if (not isinstance(gates[arm][key], bool)
                    and abs(gates[arm][key] - recorded[key]) > EPS):
                raise AssertionError(f"gate mismatch {arm}/{key}")

    output = {
        "passed": True, "checked_rows": 64,
        "checked_service_realizations": checked_services,
        "cases_sha256": case_hash, "analysis_sha256": sha256(ANALYSIS),
        "independently_recomputed": recomputed,
        "development_gates": gates,
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "passed": True, "checked_rows": 64,
        "checked_service_realizations": checked_services,
        "output": str(OUTPUT), "sha256": sha256(OUTPUT),
    }, indent=2))


if __name__ == "__main__":
    main()
