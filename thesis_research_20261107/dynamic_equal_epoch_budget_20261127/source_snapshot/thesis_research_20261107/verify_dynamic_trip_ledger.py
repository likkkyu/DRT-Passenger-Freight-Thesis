#!/usr/bin/env python3
"""Supplement the frozen formal audits with trip-level commitment checks."""

import json
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MAIN = [f"dynamic_factorial_confirmation_{arm}_v2" for arm in
        ("d0_earliest", "d1_earliest", "d2_earliest", "d1_mdw", "d2_mdw")]
COMPONENT = ["dynamic_d2_component_ablation_d1_sp_v1"] + [
    f"dynamic_d2_component_ablation_{arm}_v2_corrected"
    for arm in ("d2_sp", "d2_mp2", "d2_mp4")]
BUDGET = [f"dynamic_commitment_budget_external_{arm}_v1" for arm in
          ("b00", "b05", "b10", "b15", "b20", "b25", "b30", "inf")]
TRAFFIC = [f"dynamic_stochastic_confirmation_{arm}_{pressure}_v1"
           for arm in ("d1", "d2", "b10") for pressure in ("c0", "m", "h")]
ROAD = "../experiments/real_demand_calibration_20261126"


def verify_trip_ledger(log, order_count, minimum=4):
    accepted = defaultdict(set)
    onboard = defaultdict(set)
    delivered = defaultdict(set)
    active = {}
    started = set()
    returned = set()
    binding = {}
    for event in log:
        kind = event["event"]
        if kind not in {"accept", "trip_start", "service", "return"}:
            if kind == "reassign":
                raise ValueError("reassignment is outside the same-vehicle experiment")
            continue
        vehicle = event["vehicle"]
        trip = (vehicle, event["trip"])
        if kind == "accept":
            order = event["order"]
            if not 1 <= order <= order_count or order in binding or trip in returned:
                raise ValueError("invalid or duplicate acceptance")
            binding[order] = trip
            accepted[trip].add(order)
        elif kind == "trip_start":
            if trip in started or vehicle in active or len(accepted[trip]) < minimum:
                raise ValueError("overlapping trip or fewer than four predeparture commitments")
            started.add(trip)
            active[vehicle] = trip
        elif kind == "service":
            node = event["node"]
            if not 1 <= node <= 2 * order_count or active.get(vehicle) != trip:
                raise ValueError("service outside the active trip or invalid service node")
            order = (node - 1) % order_count + 1
            if binding.get(order) != trip:
                raise ValueError("service trip differs from commitment")
            if node <= order_count:
                if order in onboard[trip] or order in delivered[trip]:
                    raise ValueError("duplicate pickup")
                onboard[trip].add(order)
            else:
                if order not in onboard[trip]:
                    raise ValueError("delivery without pickup on the same vehicle and trip")
                onboard[trip].remove(order)
                delivered[trip].add(order)
        else:
            if (active.get(vehicle) != trip or onboard[trip]
                    or delivered[trip] != accepted[trip]):
                raise ValueError("return with outstanding commitments")
            returned.add(trip)
            del active[vehicle]
    if set(accepted) != started or started != returned:
        raise ValueError("unfinished trip or accepted orders outside completed trips")
    return len(returned), sum(map(len, delivered.values()))


def rows(directories, nested=False):
    for directory in directories:
        directory = ROOT / directory
        if nested:
            for path in sorted(directory.glob("instance_*.json")):
                result = json.loads(path.read_text())
                for method, row in result["methods"].items():
                    yield f"{path.name}:{method}", row
        else:
            with (directory / "rows.jsonl").open() as stream:
                for line_number, line in enumerate(stream, 1):
                    yield f"{directory.name}:{line_number}", json.loads(line)


def main():
    groups = [
        ("deterministic_main", MAIN, False, 640),
        ("component_ablation", COMPONENT, False, 64),
        ("commitment_budget", BUDGET, False, 128),
        ("stochastic_and_control", TRAFFIC, False, 2928),
        ("shenzhen_road", ["shenzhen_dynamic_formal_20261126"], True, 96),
        ("shenzhen_gps_transfer", [f"{ROAD}/formal_dynamic"], True, 96),
        ("shenzhen_gps_post_hoc", [f"{ROAD}/transfer_ablation_v1"], True, 96),
    ]
    results = {}
    for name, paths, nested, expected in groups:
        count = trips = deliveries = 0
        for key, row in rows(paths, nested):
            try:
                row_trips, row_deliveries = verify_trip_ledger(
                    row["log"], len(row["releases"]))
                if row_trips != row["trips"] or row_deliveries != row["completed"]:
                    raise ValueError("archived aggregate differs from replay")
            except ValueError as exc:
                raise ValueError(f"{name} {key}: {exc}") from exc
            count += 1
            trips += row_trips
            deliveries += row_deliveries
        if count != expected:
            raise ValueError(f"{name}: expected {expected} trajectories, got {count}")
        results[name] = dict(trajectories=count, trips=trips, deliveries=deliveries)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
