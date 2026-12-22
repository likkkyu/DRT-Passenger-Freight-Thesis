"""Cut archived static trips mid-route and replay every remaining suffix."""

import argparse
import json
import math
from pathlib import Path

import torch

from dynamic_suffix import OnboardOrder, SuffixPlan, VehicleState, replay_suffix
from paired_fleet_study import C, PROFILE
from threshold_model import ThresholdEngine


HERE = Path(__file__).resolve().parent


def as_lists(sample):
    return {key: value.tolist() if hasattr(value, "tolist") else value
            for key, value in sample.items()}


def timing_by_route(plan):
    result = {}
    for vehicle_id, chain in enumerate(plan["chains"]):
        for route_id, timing in chain:
            if route_id in result:
                raise ValueError("duplicate route timing")
            result[route_id] = (vehicle_id, timing)
    if sorted(result) != list(range(len(plan["routes"]))):
        raise ValueError("missing route timing")
    return result


def state_before(sample, route, starts, departure, cut, vehicle_id, config):
    n = len(sample["loc"]) // 2
    service = 60 * config["SERVICE_TIME"]
    onboard = {}
    completed = set()
    passenger_load = cargo_load = 0.0
    for node, start in zip(route[:cut], starts[:cut]):
        j = node - 1
        order = j % n + 1
        if node <= n:
            onboard[order] = start + service
        else:
            del onboard[order]
            completed.add(order)
        passenger_load += sample["demand_passenger"][j]
        cargo_load += sample["demand_cargo"][j]
    previous = route[cut - 1] if cut else 0
    ready = starts[cut - 1] + service if cut else departure
    required = tuple(sorted({(node - 1) % n + 1 for node in route}))
    return VehicleState(vehicle_id=vehicle_id, node=previous, ready_time=ready,
                        trip_departure=departure, passenger_load=passenger_load,
                        cargo_load=cargo_load,
                        onboard=tuple(OnboardOrder(order, pickup_finish)
                                      for order, pickup_finish in sorted(onboard.items())),
                        completed=tuple(sorted(completed)), required=required)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit-rows", type=int)
    parser.add_argument("--output", type=Path,
                        default=HERE / "dynamic_suffix_replay_v1.json")
    args = parser.parse_args()
    archive = HERE / "threshold_confirmation_v1"
    samples = torch.load(archive / "cases.pt", map_location="cpu", weights_only=True)["data"]
    rows = [json.loads(line) for line in (archive / "rows.jsonl").read_text().splitlines()]
    if args.limit_rows is not None:
        rows = rows[:args.limit_rows]

    checked_routes = checked_cuts = 0
    maximum_start_error = maximum_return_error = 0.0
    for row in rows:
        sample = samples[row["instance"]]
        plain = as_lists(sample)
        engine = ThresholdEngine(sample, C, PROFILE, row["minimum"], vehicles=9)
        for arm in ("pool_only", "plan"):
            saved = row[arm]
            timings = timing_by_route(saved)
            for route_id, route in enumerate(saved["routes"]):
                vehicle_id, timing = timings[route_id]
                departure, starts, expected_return = timing
                for cut, next_node in enumerate(route):
                    state = state_before(plain, route, starts, departure, cut, vehicle_id, C)
                    previous = state.node
                    next_arrival = state.ready_time + 60 * engine.distance[previous][next_node] / C["VEHICLE_SPEED"]
                    plan = SuffixPlan(next_node, next_arrival, tuple(route[cut + 1:]))
                    certificate = replay_suffix(engine, state, plan, row["minimum"])
                    start_error = max(abs(a - b) for a, b in zip(certificate.starts, starts[cut:]))
                    return_error = abs(certificate.returned - expected_return)
                    maximum_start_error = max(maximum_start_error, start_error)
                    maximum_return_error = max(maximum_return_error, return_error)
                    if start_error > 1e-7 or return_error > 1e-7:
                        raise ValueError((row["instance"], row["cap"], row["minimum"],
                                          arm, route_id, cut, start_error, return_error))
                    checked_cuts += 1
                checked_routes += 1

    report = dict(status="passed", source=str(archive.relative_to(HERE)),
                  rows=len(rows), plans=2 * len(rows), routes=checked_routes,
                  mid_arc_cuts=checked_cuts,
                  maximum_start_error=maximum_start_error,
                  maximum_return_error=maximum_return_error,
                  semantics="At each cut the next destination and its arrival are frozen; only the later suffix remains flexible.")
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(args.output).name).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
