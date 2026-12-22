"""Read-only analysis of real-time insertion behavior in archived formal logs."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "dynamic_insertion_metrics_protocol_20261110.md"
FORMAL = HERE / "dynamic_factorial_confirmation_analysis_v1.json"
OPERATIONAL = HERE / "dynamic_operational_metrics_v1.json"
OUTPUT = HERE / "dynamic_insertion_metrics_v1.json"
GROUPS = {
    "D0-E": HERE / "dynamic_factorial_confirmation_d0_earliest_v2",
    "D1-E": HERE / "dynamic_factorial_confirmation_d1_earliest_v2",
    "D2-E": HERE / "dynamic_factorial_confirmation_d2_earliest_v2",
}
KEYS = {"D0-E": "d0e", "D1-E": "d1e", "D2-E": "d2e"}
EPS = 1e-9
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261110


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mean_or_none(values):
    return float(statistics.mean(values)) if values else None


def percentile_or_none(values, q):
    if not values:
        return None
    return float(np.percentile(np.asarray(values, dtype=float), q))


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def reconstruct(row: dict) -> tuple[dict, list[dict]]:
    """Rebuild request/vehicle state and classify every dynamic acceptance."""
    n = len(row["releases"])
    releases = {int(key): float(value) for key, value in row["releases"].items()}
    deadlines = {int(key): float(value)
                 for key, value in row["answer_deadlines"].items()}
    requests = {
        order: {"status": "unreleased", "accept": None, "pickup": None,
                "delivery": None, "vehicle": None, "trip": None}
        for order in releases
    }
    vehicles = {
        vehicle: {"phase": "depot", "trip": None, "trip_start": None,
                  "target": None, "services": 0}
        for vehicle in range(row["cap"])
    }
    frozen_witnesses = defaultdict(list)
    insertions = []
    dynamic_accept_responses = []
    dynamic_reject_responses = []
    expected_sequence = 0
    last_time = -math.inf
    trips = 0

    for event in row["log"]:
        if event["sequence"] != expected_sequence:
            raise ValueError("event sequence gap")
        expected_sequence += 1
        now = float(event["time"])
        if now < last_time - EPS:
            raise ValueError("event time moved backward")
        last_time = now
        kind = event["event"]

        if kind == "release":
            order = event["order"]
            if requests[order]["status"] != "unreleased":
                raise ValueError("duplicate release")
            if abs(now - releases[order]) > EPS:
                raise ValueError("release time mismatch")
            requests[order]["status"] = "released"
        elif kind == "accept":
            order = event["order"]
            request = requests[order]
            if request["status"] != "released":
                raise ValueError("invalid acceptance transition")
            if now > deadlines[order] + EPS:
                raise ValueError("acceptance after deadline")
            vehicle_id, trip = event["vehicle"], event["trip"]
            vehicle = vehicles[vehicle_id]
            dynamic = releases[order] > EPS
            response = now - releases[order]
            if response < -EPS:
                raise ValueError("acceptance before release")
            if dynamic:
                dynamic_accept_responses.append(response)
            active = (vehicle["trip"] == trip and vehicle["trip_start"] is not None
                      and vehicle["phase"] in {"ready", "committed"})
            frozen = active and vehicle["phase"] == "committed"
            ready = active and vehicle["phase"] == "ready"
            if active and "plan_pool" not in event:
                raise ValueError("active-trip acceptance lacks plan-pool evidence")
            if not active and "plan_pool" in event:
                raise ValueError("depot acceptance unexpectedly has plan-pool evidence")
            record = None
            if dynamic:
                record = {
                    "order": order,
                    "accept_time": now,
                    "response_minutes": response,
                    "vehicle": vehicle_id,
                    "trip": trip,
                    "mode": ("frozen_operation" if frozen else
                             "node_ready" if ready else "depot_group"),
                    "active_trip": active,
                    "services_before": vehicle["services"] if active else None,
                    "elapsed_from_trip_start": (
                        now - vehicle["trip_start"] if active else None),
                    "plan_pool": event.get("plan_pool"),
                    "frozen_target": vehicle["target"] if frozen else None,
                    "pickup_start": None,
                    "delivery_start": None,
                }
                insertions.append(record)
                if frozen:
                    frozen_witnesses[(vehicle_id, trip)].append(record)
            request.update(status="accepted", accept=now, vehicle=vehicle_id,
                           trip=trip, record=record)
        elif kind == "reject":
            order = event["order"]
            request = requests[order]
            if request["status"] != "released":
                raise ValueError("invalid rejection transition")
            if now > deadlines[order] + EPS:
                raise ValueError("rejection after deadline")
            if releases[order] > EPS:
                dynamic_reject_responses.append(now - releases[order])
            request["status"] = "rejected"
        elif kind == "trip_start":
            vehicle = vehicles[event["vehicle"]]
            if vehicle["phase"] != "depot" or vehicle["trip"] is not None:
                raise ValueError("overlapping trip")
            vehicle.update(phase="ready", trip=event["trip"], trip_start=now,
                           target=None, services=0)
            trips += 1
        elif kind == "leg_start":
            vehicle = vehicles[event["vehicle"]]
            if (vehicle["phase"] != "ready" or vehicle["trip"] != event["trip"]
                    or vehicle["target"] is not None):
                raise ValueError("invalid leg start")
            vehicle.update(phase="committed", target=event["target"])
        elif kind == "service":
            vehicle_id, trip = event["vehicle"], event["trip"]
            vehicle = vehicles[vehicle_id]
            if (vehicle["phase"] != "committed" or vehicle["trip"] != trip
                    or vehicle["target"] != event["node"]):
                raise ValueError("service does not match frozen operation")
            witnesses = frozen_witnesses.pop((vehicle_id, trip), [])
            if any(item["frozen_target"] != event["node"] for item in witnesses):
                raise ValueError("frozen target changed after insertion")
            node = event["node"]
            order = (node - 1) % n + 1
            request = requests[order]
            if node <= n:
                if (request["status"] != "accepted"
                        or request["vehicle"] != vehicle_id
                        or request["trip"] != trip):
                    raise ValueError("invalid pickup")
                request["status"] = "onboard"
                request["pickup"] = float(event["start"])
                if request.get("record") is not None:
                    request["record"]["pickup_start"] = float(event["start"])
            else:
                if request["status"] != "onboard":
                    raise ValueError("invalid delivery")
                request["status"] = "delivered"
                request["delivery"] = float(event["start"])
                if request.get("record") is not None:
                    request["record"]["delivery_start"] = float(event["start"])
            vehicle.update(phase="ready", target=None,
                           services=vehicle["services"] + 1)
        elif kind == "return_leg_start":
            vehicle = vehicles[event["vehicle"]]
            if vehicle["phase"] != "ready" or vehicle["trip"] != event["trip"]:
                raise ValueError("invalid return leg")
            vehicle.update(phase="returning", target=0)
        elif kind == "return":
            vehicle = vehicles[event["vehicle"]]
            if vehicle["phase"] != "returning" or vehicle["trip"] != event["trip"]:
                raise ValueError("invalid return")
            vehicle.update(phase="turnaround", target=None)
        elif kind == "turnaround_complete":
            vehicle = vehicles[event["vehicle"]]
            if vehicle["phase"] != "turnaround":
                raise ValueError("invalid turnaround")
            vehicle.update(phase="depot", trip=None, trip_start=None,
                           target=None, services=0)
        elif kind == "reassign":
            raise ValueError("D0/D1/D2-E insertion analysis must not contain reassignments")
        else:
            raise ValueError(f"unknown event kind {kind}")

    if frozen_witnesses:
        raise ValueError("unresolved frozen-operation witness")
    if any(item["status"] not in {"delivered", "rejected"}
           for item in requests.values()):
        raise ValueError("nonterminal request")
    if any(vehicle["phase"] != "depot" for vehicle in vehicles.values()):
        raise ValueError("vehicle did not finish turnaround")
    if any(item["pickup_start"] is None or item["delivery_start"] is None
           for item in insertions if item["mode"] != "depot_group"):
        raise ValueError("active insertion did not finish pickup and delivery")

    dynamic_orders = [order for order, released in releases.items() if released > EPS]
    dynamic_completed = sum(requests[order]["status"] == "delivered"
                            for order in dynamic_orders)
    dynamic_rejected = sum(requests[order]["status"] == "rejected"
                           for order in dynamic_orders)
    if dynamic_completed + dynamic_rejected != len(dynamic_orders):
        raise ValueError("dynamic requests are not terminal")
    accepted_records = [item for item in insertions]
    active_records = [item for item in insertions if item["active_trip"]]
    frozen_records = [item for item in active_records
                      if item["mode"] == "frozen_operation"]
    ready_records = [item for item in active_records if item["mode"] == "node_ready"]
    depot_records = [item for item in insertions if item["mode"] == "depot_group"]

    pickup_leads = [item["pickup_start"] - item["accept_time"]
                    for item in active_records]
    delivery_leads = [item["delivery_start"] - item["accept_time"]
                      for item in active_records]
    if any(value < -EPS for value in pickup_leads + delivery_leads):
        raise ValueError("negative insertion service lead")
    plan_pools = [item["plan_pool"] for item in active_records]
    if any(value is None or not 1 <= value <= row["plan_pool_size"]
           for value in plan_pools):
        raise ValueError("invalid plan-pool size")

    metrics = {
        "dynamic_orders": len(dynamic_orders),
        "dynamic_completed": dynamic_completed,
        "dynamic_completion_rate": dynamic_completed / len(dynamic_orders),
        "dynamic_rejected": dynamic_rejected,
        "depot_group_acceptances": len(depot_records),
        "active_trip_insertions": len(active_records),
        "frozen_operation_insertions": len(frozen_records),
        "node_ready_insertions": len(ready_records),
        "active_insertion_share_of_dynamic_completed": (
            len(active_records) / dynamic_completed if dynamic_completed else 0.0),
        "frozen_share_of_active_insertions": (
            len(frozen_records) / len(active_records) if active_records else None),
        "mean_dynamic_accepted_response": mean_or_none(dynamic_accept_responses),
        "p95_dynamic_accepted_response": percentile_or_none(
            dynamic_accept_responses, 95),
        "mean_dynamic_rejected_response": mean_or_none(dynamic_reject_responses),
        "p95_dynamic_rejected_response": percentile_or_none(
            dynamic_reject_responses, 95),
        "mean_active_accept_to_pickup": mean_or_none(pickup_leads),
        "p95_active_accept_to_pickup": percentile_or_none(pickup_leads, 95),
        "mean_active_accept_to_delivery": mean_or_none(delivery_leads),
        "p95_active_accept_to_delivery": percentile_or_none(delivery_leads, 95),
        "mean_services_before_insertion": mean_or_none(
            [item["services_before"] for item in active_records]),
        "mean_elapsed_trip_at_insertion": mean_or_none(
            [item["elapsed_from_trip_start"] for item in active_records]),
        "mean_plan_pool": mean_or_none(plan_pools),
        "full_plan_pool_share": (
            sum(value == row["plan_pool_size"] for value in plan_pools)
            / len(plan_pools) if plan_pools else None),
        "algorithm_seconds": float(row["algorithm_seconds"]),
        "mean_decision_seconds": float(row["mean_decision_seconds"]),
        "p95_decision_seconds": float(row["p95_decision_seconds"]),
        "max_decision_seconds": float(row["max_decision_seconds"]),
    }
    if dynamic_completed != len(accepted_records):
        raise ValueError("dynamic accepted records do not match dynamic completion")
    if trips != row["trips"]:
        raise ValueError("trip count mismatch")
    return metrics, insertions


def bootstrap_difference(left, right, rng):
    pairs = [(float(a), float(b)) for a, b in zip(left, right)
             if a is not None and b is not None]
    if not pairs:
        return None
    differences = np.asarray([a - b for a, b in pairs], dtype=float)
    draws = rng.integers(0, len(differences), size=(BOOTSTRAP_DRAWS, len(differences)))
    boot = differences[draws].mean(axis=1)
    positive = int(np.sum(differences > EPS))
    negative = int(np.sum(differences < -EPS))
    return {
        "paired_instances": len(differences),
        "mean_difference": float(differences.mean()),
        "pointwise_95_percent_interval": [
            float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
        "positive_zero_negative": [positive,
                                   len(differences) - positive - negative,
                                   negative],
    }


def main() -> None:
    formal = json.loads(FORMAL.read_text(encoding="utf-8"))
    operational = json.loads(OPERATIONAL.read_text(encoding="utf-8"))
    if not formal.get("common_inputs_verified"):
        raise RuntimeError("formal common-input verification is absent")
    expected_hashes = formal["rows_sha256"]
    operational_rows = {
        (item["arm"], item["cap"], float(item["answer_window"]), item["instance"]):
        item["metrics"] for item in operational["row_metrics"]
        if item["arm"] in GROUPS
    }
    source_artifacts = {}
    row_metrics = []
    event_records = []

    for arm, directory in GROUPS.items():
        rows_path = directory / "rows.jsonl"
        cases_path = directory / "cases.pt"
        if sha256(rows_path) != expected_hashes[KEYS[arm]]:
            raise RuntimeError(f"archived row hash changed for {arm}")
        rows = load_jsonl(rows_path)
        if len(rows) != 128:
            raise RuntimeError(f"unexpected row count for {arm}")
        source_artifacts[arm] = {
            "directory": directory.name,
            "rows_sha256": sha256(rows_path),
            "cases_sha256": sha256(cases_path),
        }
        for row in rows:
            metrics, insertions = reconstruct(row)
            key = (arm, row["cap"], float(row["answer_window"]), row["instance"])
            archived = operational_rows[key]
            if metrics["active_trip_insertions"] != archived["enroute_acceptances"]:
                raise RuntimeError("active insertion count disagrees with prior replay")
            row_metrics.append({
                "arm": arm,
                "cap": row["cap"],
                "answer_window": float(row["answer_window"]),
                "instance": row["instance"],
                "completed": row["completed"],
                "metrics": metrics,
            })
            for item in insertions:
                event_records.append({
                    "arm": arm,
                    "cap": row["cap"],
                    "answer_window": float(row["answer_window"]),
                    "instance": row["instance"],
                    **item,
                })

    case_hashes = {item["cases_sha256"] for item in source_artifacts.values()}
    if len(case_hashes) != 1:
        raise RuntimeError("formal arms do not share byte-identical cases")

    metric_names = list(row_metrics[0]["metrics"])
    layer_means = []
    comparisons = []
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    for cap, window in ((5, 15.0), (5, 45.0), (6, 15.0), (6, 45.0)):
        layer = [item for item in row_metrics
                 if item["cap"] == cap and item["answer_window"] == window]
        by_arm = {arm: sorted([item for item in layer if item["arm"] == arm],
                              key=lambda item: item["instance"])
                  for arm in GROUPS}
        if any(len(items) != 32 for items in by_arm.values()):
            raise RuntimeError("incomplete layer")
        means = {}
        for arm, items in by_arm.items():
            means[arm] = {}
            for metric in metric_names:
                values = [item["metrics"][metric] for item in items
                          if item["metrics"][metric] is not None]
                means[arm][metric] = {
                    "mean": mean_or_none(values),
                    "instances_with_value": len(values),
                }
        layer_means.append({"cap": cap, "answer_window": window,
                            "instances": 32, "arms": means})

        for left_arm, right_arm, label in (
                ("D1-E", "D0-E", "D1-E_minus_D0-E"),
                ("D2-E", "D1-E", "D2-E_minus_D1-E")):
            outcomes = {}
            for metric in metric_names:
                left = [item["metrics"][metric] for item in by_arm[left_arm]]
                right = [item["metrics"][metric] for item in by_arm[right_arm]]
                outcomes[metric] = bootstrap_difference(left, right, rng)
            comparisons.append({"comparison": label, "cap": cap,
                                "answer_window": window, "outcomes": outcomes})

    output = {
        "version": 1,
        "analysis_scope": "read-only insertion-focused replay of formal D0/D1/D2-E logs",
        "protocol_sha256": sha256(PROTOCOL),
        "formal_analysis_sha256": sha256(FORMAL),
        "operational_analysis_sha256": sha256(OPERATIONAL),
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "source_artifacts": source_artifacts,
        "assertions": {
            "common_cases_byte_identical": True,
            "event_state_transitions_checked": True,
            "frozen_next_operation_checked": True,
            "terminal_dynamic_requests_checked": True,
            "active_insertion_counts_match_prior_independent_replay": True,
            "all_384_rows_included": len(row_metrics) == 384,
        },
        "rows": len(row_metrics),
        "insertion_events": len(event_records),
        "row_metrics": row_metrics,
        "insertion_event_records": event_records,
        "arm_layer_means": layer_means,
        "paired_comparisons": comparisons,
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps({
        "passed": all(output["assertions"].values()),
        "rows": output["rows"],
        "insertion_events": output["insertion_events"],
        "output": str(OUTPUT),
        "output_sha256": sha256(OUTPUT),
    }, indent=2))


if __name__ == "__main__":
    main()
