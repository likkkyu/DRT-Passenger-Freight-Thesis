"""Recover operational metrics from archived dynamic-confirmation event logs.

This analysis is deliberately read-only: it does not invoke the simulator or
change any archived route.  Definitions are frozen in
dynamic_operational_metrics_protocol_20261110.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

import numpy as np
import torch

from paired_fleet_study import C, PROFILE
from threshold_model import ThresholdEngine


HERE = Path(__file__).resolve().parent
EPS = 1e-9
GROUPS = {
    "D0-E": "dynamic_factorial_confirmation_d0_earliest_v2",
    "D1-E": "dynamic_factorial_confirmation_d1_earliest_v2",
    "D2-E": "dynamic_factorial_confirmation_d2_earliest_v2",
    "D1-W": "dynamic_factorial_confirmation_d1_mdw_v2",
    "D2-W": "dynamic_factorial_confirmation_d2_mdw_v2",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values, q):
    if not values:
        return None
    return float(np.percentile(np.asarray(values, dtype=float), q))


def mean_or_none(values):
    return float(statistics.mean(values)) if values else None


def sample_plain(sample):
    return {key: value.tolist() if hasattr(value, "tolist") else value
            for key, value in sample.items()}


def reconstruct_row(sample, row, turnaround_minutes):
    """Replay one saved event log and return metrics plus strict assertions."""
    engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
    plain = sample_plain(sample)
    n = engine.n
    opening = engine.c["OPERATION_START"]
    releases = {int(k): float(v) for k, v in row["releases"].items()}
    deadlines = {int(k): float(v) for k, v in row["answer_deadlines"].items()}
    passenger = {order: int(plain["node_type"][order - 1]) == 1
                 for order in releases}

    requests = {order: {"status": "unreleased", "vehicle": None,
                        "trip": None, "answer": None}
                for order in releases}
    vehicles = {vehicle: {"node": 0, "trip": None, "phase": "depot",
                          "onboard": set(), "trip_start": None,
                          "target": None, "expected_arrival": None,
                          "returned": None}
                for vehicle in range(row["cap"])}
    total_distance = 0.0
    load_distance = {"empty_distance": 0.0,
                     "passenger_only_distance": 0.0,
                     "cargo_only_distance": 0.0,
                     "mixed_distance": 0.0}
    accepted_response, rejected_response = [], []
    lateness, trip_durations = [], []
    delivery_orders = []
    enroute_acceptances = 0
    reassignments = 0
    expected_sequence = 0
    last_time = -math.inf

    def add_leg(source, target, onboard):
        nonlocal total_distance
        distance = float(engine.distance[source][target])
        total_distance += distance
        has_passenger = any(passenger[order] for order in onboard)
        has_cargo = any(not passenger[order] for order in onboard)
        if has_passenger and has_cargo:
            key = "mixed_distance"
        elif has_passenger:
            key = "passenger_only_distance"
        elif has_cargo:
            key = "cargo_only_distance"
        else:
            key = "empty_distance"
        load_distance[key] += distance

    for event in row["log"]:
        if event["sequence"] != expected_sequence:
            raise ValueError("event sequence gap")
        expected_sequence += 1
        when = float(event["time"])
        if when < last_time - EPS:
            raise ValueError("event time moved backward")
        last_time = when
        kind = event["event"]

        if kind == "release":
            order = event["order"]
            request = requests[order]
            if request["status"] != "unreleased" or abs(when - releases[order]) > EPS:
                raise ValueError("release mismatch")
            request["status"] = "released"
        elif kind == "accept":
            order, vehicle_id, trip = event["order"], event["vehicle"], event["trip"]
            request = requests[order]
            vehicle = vehicles[vehicle_id]
            if request["status"] != "released":
                raise ValueError("invalid acceptance transition")
            response = when - releases[order]
            if response < -EPS or when > deadlines[order] + EPS:
                raise ValueError("acceptance response outside release/deadline")
            accepted_response.append(response)
            if (releases[order] > EPS and vehicle["trip"] == trip
                    and vehicle["trip_start"] is not None):
                enroute_acceptances += 1
            request.update(status="accepted", vehicle=vehicle_id, trip=trip,
                           answer=when)
        elif kind == "reassign":
            order = event["order"]
            request = requests[order]
            if request["status"] != "accepted":
                raise ValueError("only an unpicked accepted order can be reassigned")
            if request["vehicle"] != event["from_vehicle"]:
                raise ValueError("reassignment source mismatch")
            request.update(vehicle=event["to_vehicle"], trip=event["to_trip"])
            reassignments += 1
        elif kind == "reject":
            order = event["order"]
            request = requests[order]
            if request["status"] != "released":
                raise ValueError("invalid rejection transition")
            response = when - releases[order]
            if response < -EPS or when > deadlines[order] + EPS:
                raise ValueError("rejection response outside release/deadline")
            rejected_response.append(response)
            request.update(status="rejected", answer=when)
        elif kind == "trip_start":
            vehicle = vehicles[event["vehicle"]]
            if vehicle["phase"] != "depot" or vehicle["trip"] is not None:
                raise ValueError("overlapping trip")
            vehicle.update(trip=event["trip"], phase="ready", trip_start=when,
                           node=0, onboard=set())
        elif kind == "leg_start":
            vehicle = vehicles[event["vehicle"]]
            if (vehicle["trip"] != event["trip"] or vehicle["phase"] != "ready"
                    or vehicle["node"] != event["source"]):
                raise ValueError("invalid leg continuity")
            add_leg(event["source"], event["target"], vehicle["onboard"])
            expected_arrival = when + (60 * float(engine.distance[event["source"]][event["target"]])
                                       / engine.c["VEHICLE_SPEED"])
            if abs(expected_arrival - float(event["arrival"])) > EPS:
                raise ValueError("leg travel certificate mismatch")
            vehicle.update(phase="committed", target=event["target"],
                           expected_arrival=expected_arrival)
        elif kind == "service":
            vehicle = vehicles[event["vehicle"]]
            node = event["node"]
            if (vehicle["trip"] != event["trip"] or vehicle["phase"] != "committed"
                    or vehicle["target"] != node
                    or abs(vehicle["expected_arrival"] - float(event["arrival"])) > EPS):
                raise ValueError("service without committed leg")
            order = (node - 1) % n + 1
            request = requests[order]
            if node <= n:
                if request["status"] != "accepted" or request["vehicle"] != event["vehicle"]:
                    raise ValueError("invalid pickup")
                request["status"] = "onboard"
                vehicle["onboard"].add(order)
            else:
                if request["status"] != "onboard" or order not in vehicle["onboard"]:
                    raise ValueError("invalid delivery")
                request["status"] = "delivered"
                vehicle["onboard"].remove(order)
                delivery_orders.append(order)
                late = (plain["time_windows"][node - 1][1] - opening) * 60
                lateness.append(max(0.0, float(event["arrival"]) - late))
            vehicle.update(node=node, phase="ready", target=None,
                           expected_arrival=None)
        elif kind == "return_leg_start":
            vehicle = vehicles[event["vehicle"]]
            if (vehicle["trip"] != event["trip"] or vehicle["phase"] != "ready"
                    or vehicle["node"] != event["source"] or vehicle["onboard"]):
                raise ValueError("invalid return leg")
            add_leg(event["source"], 0, vehicle["onboard"])
            expected_return = when + (60 * float(engine.distance[event["source"]][0])
                                      / engine.c["VEHICLE_SPEED"])
            if abs(expected_return - float(event["returned"])) > EPS:
                raise ValueError("return travel certificate mismatch")
            vehicle.update(phase="returning", returned=expected_return)
        elif kind == "return":
            vehicle = vehicles[event["vehicle"]]
            if (vehicle["trip"] != event["trip"] or vehicle["phase"] != "returning"
                    or abs(vehicle["returned"] - when) > EPS):
                raise ValueError("invalid return")
            trip_durations.append(when - vehicle["trip_start"])
            vehicle["phase"] = "turnaround"
        elif kind == "turnaround_complete":
            vehicle = vehicles[event["vehicle"]]
            if (vehicle["phase"] != "turnaround"
                    or abs(when - vehicle["returned"] - turnaround_minutes) > EPS):
                raise ValueError("turnaround without return")
            vehicle.update(node=0, trip=None, phase="depot", onboard=set(),
                           trip_start=None, target=None, expected_arrival=None,
                           returned=None)
        else:
            raise ValueError(f"unknown event {kind}")

    completed = len(delivery_orders)
    passenger_completed = sum(passenger[order] for order in delivery_orders)
    rejected = sum(request["status"] == "rejected" for request in requests.values())
    if (completed != row["completed"]
            or passenger_completed != row["passenger_completed"]
            or completed - passenger_completed != row["cargo_completed"]
            or rejected != row["rejected"]
            or len(trip_durations) != row["trips"]
            or reassignments != row["reassignments"]):
        raise ValueError("reconstructed core metric mismatch")
    if any(request["status"] not in {"delivered", "rejected"}
           for request in requests.values()):
        raise ValueError("nonterminal request")
    if any(vehicle["phase"] != "depot" for vehicle in vehicles.values()):
        raise ValueError("vehicle did not complete turnaround")
    classified = sum(load_distance.values())
    if abs(classified - total_distance) > EPS:
        raise ValueError("load-distance partition mismatch")
    late_positive = [value for value in lateness if value > EPS]
    metrics = {
        "total_distance": total_distance,
        **load_distance,
        "empty_share": load_distance["empty_distance"] / total_distance if total_distance else 0.0,
        "distance_per_completed": total_distance / completed if completed else None,
        "total_delivery_lateness": sum(lateness),
        "mean_lateness_per_completed": statistics.mean(lateness) if lateness else 0.0,
        "late_order_share": len(late_positive) / completed if completed else 0.0,
        "max_delivery_lateness": max(lateness, default=0.0),
        "mean_accepted_response": mean_or_none(accepted_response),
        "p95_accepted_response": percentile(accepted_response, 95),
        "mean_rejected_response": mean_or_none(rejected_response),
        "p95_rejected_response": percentile(rejected_response, 95),
        "mean_trip_duration": mean_or_none(trip_durations),
        "vehicle_active_time": sum(trip_durations),
        "enroute_acceptances": enroute_acceptances,
        "reassignments": reassignments,
    }
    return metrics


def bootstrap_difference(values, seed, draws=10_000):
    array = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = rng.choice(array, size=(draws, len(array)), replace=True).mean(axis=1)
    return [float(value) for value in np.percentile(means, [2.5, 97.5])]


def derived_seed(label):
    return int.from_bytes(hashlib.sha256(label.encode()).digest()[:8], "big")


def summarize(rows):
    metric_names = list(rows[0]["metrics"])
    arms = []
    for arm in GROUPS:
        for cap in (5, 6):
            for window in (15.0, 45.0):
                group = [row for row in rows if row["arm"] == arm
                         and row["cap"] == cap and row["answer_window"] == window]
                if len(group) != 32:
                    raise ValueError("unexpected arm-layer size")
                means = {metric: mean_or_none(
                    [row["metrics"][metric] for row in group
                     if row["metrics"][metric] is not None])
                    for metric in metric_names}
                means.update(completed=statistics.mean(row["completed"] for row in group),
                             trips=statistics.mean(row["trips"] for row in group))
                arms.append({"arm": arm, "cap": cap, "answer_window": window,
                             "cases": len(group), "means": means})

    comparisons = []
    for left, right, label in (("D1-E", "D0-E", "D1-E_minus_D0-E"),
                               ("D2-E", "D1-E", "D2-E_minus_D1-E")):
        for cap in (5, 6):
            for window in (15.0, 45.0):
                left_rows = {(row["instance"]): row for row in rows
                             if row["arm"] == left and row["cap"] == cap
                             and row["answer_window"] == window}
                right_rows = {(row["instance"]): row for row in rows
                              if row["arm"] == right and row["cap"] == cap
                              and row["answer_window"] == window}
                if set(left_rows) != set(right_rows) or len(left_rows) != 32:
                    raise ValueError("paired-key mismatch")
                outcome_names = ["completed", "trips", *metric_names]
                outcomes = {}
                for outcome in outcome_names:
                    differences = []
                    for instance in sorted(left_rows):
                        lhs = (left_rows[instance][outcome] if outcome in {"completed", "trips"}
                               else left_rows[instance]["metrics"][outcome])
                        rhs = (right_rows[instance][outcome] if outcome in {"completed", "trips"}
                               else right_rows[instance]["metrics"][outcome])
                        if lhs is None or rhs is None:
                            continue
                        differences.append(float(lhs - rhs))
                    if len(differences) != 32:
                        outcomes[outcome] = {"identifiable": False}
                        continue
                    outcomes[outcome] = {
                        "identifiable": True,
                        "mean_difference": float(statistics.mean(differences)),
                        "pointwise_95_percent_interval": bootstrap_difference(
                            differences, derived_seed(f"{label}:{cap}:{window}:{outcome}")),
                        "positive_zero_negative": [
                            sum(value > EPS for value in differences),
                            sum(abs(value) <= EPS for value in differences),
                            sum(value < -EPS for value in differences),
                        ],
                    }
                comparisons.append({"comparison": label, "cap": cap,
                                    "answer_window": window, "cases": 32,
                                    "outcomes": outcomes})
    return arms, comparisons


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path,
                        default=HERE / "dynamic_operational_metrics_v1.json")
    args = parser.parse_args()
    detailed = []
    source_artifacts = {}
    reference_case_hash = None

    for arm, dirname in GROUPS.items():
        folder = HERE / dirname
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise ValueError(f"archived hash mismatch: {dirname}/{filename}")
        case_hash = sha256(folder / "cases.pt")
        if reference_case_hash is None:
            reference_case_hash = case_hash
        elif case_hash != reference_case_hash:
            raise ValueError("formal arms do not use byte-identical common cases")
        source_artifacts[arm] = {
            "directory": dirname,
            "cases_sha256": case_hash,
            "rows_sha256": summary["rows_sha256"],
            "protocol_sha256": summary["protocol_sha256"],
        }
        samples = torch.load(folder / "cases.pt", map_location="cpu",
                             weights_only=True)["data"]
        rows = [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()]
        if len(rows) != 128:
            raise ValueError(f"unexpected row count in {dirname}")
        for row in rows:
            metrics = reconstruct_row(samples[row["instance"]], row,
                                      protocol["turnaround_minutes"])
            detailed.append({
                "arm": arm,
                "instance": row["instance"],
                "cap": row["cap"],
                "answer_window": float(row["answer_window"]),
                "completed": row["completed"],
                "passenger_completed": row["passenger_completed"],
                "cargo_completed": row["cargo_completed"],
                "trips": row["trips"],
                "metrics": metrics,
            })

    keys = {(row["arm"], row["instance"], row["cap"], row["answer_window"])
            for row in detailed}
    if len(detailed) != 640 or len(keys) != 640:
        raise ValueError("missing or duplicate formal row")
    arm_summary, comparisons = summarize(detailed)
    result = {
        "version": "dynamic_operational_metrics_v1",
        "protocol": "dynamic_operational_metrics_protocol_20261110.md",
        "analysis_scope": "read-only post-hoc replay of all archived formal logs",
        "distance_unit": "same raw distance unit as the archived WTC instances",
        "lateness_definition": "max(0, delivery arrival - delivery window late)",
        "rows": len(detailed),
        "assertions": {
            "all_640_rows_included": True,
            "common_cases_byte_identical": True,
            "core_metrics_reconstructed": True,
            "load_distance_partition_exact_within_1e-9": True,
            "terminal_requests_and_vehicle_turnaround_checked": True,
        },
        "source_artifacts": source_artifacts,
        "arm_layer_means": arm_summary,
        "paired_comparisons": comparisons,
        "row_metrics": detailed,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                      sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "rows": len(detailed),
                      "output": str(args.output),
                      "sha256": sha256(args.output)}, indent=2))


if __name__ == "__main__":
    main()
