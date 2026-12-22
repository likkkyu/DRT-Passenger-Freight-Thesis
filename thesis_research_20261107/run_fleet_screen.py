"""Read-only scheduling study on archived N50 routes, before route redesign."""

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

import scipy
import torch

from chain_timing import Stop, Trip
from fleet_timing import departure_envelope, minimum_fleet, select_trips

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments/hard4_lns_20261106"))
from route_engine import RouteEngine

TIME_TOLERANCE_MINUTES = 60 * 1e-4


def from_route(engine, route, tolerance=TIME_TOLERANCE_MINUTES):
    metrics = engine.route(route)
    if metrics is None or len(metrics["orders"]) < 4:
        raise ValueError("Route fails the original hard-four audit")
    c, s, n = engine.c, engine.s, engine.n
    speed = c["VEHICLE_SPEED"]
    start = c["OPERATION_START"]
    closing = 60 * (c["OPERATION_END"] - start)
    stops, rides, deliveries = [], [], []
    pickups = {}
    previous = 0
    for i, node in enumerate(route):
        index = node - 1
        earliest, latest = (60 * (t - start) for t in s["time_windows"][index])
        passenger = s["node_type"][index] == 1
        travel = 60 * engine.distance[previous][node] / speed
        if node <= n:
            pickups[node] = i
            deadline = latest + tolerance if passenger or c["HARD_CARGO_PICKUP_TIMEWINDOW"] else None
        else:
            pickup = node - n
            deadline = None
            deliveries.append((i, passenger, latest))
            if passenger:
                direct = 60 * engine.distance[pickup][node] / speed
                limit = min(c["PASSENGER_MAX_RIDE_TIME_MINUTES"],
                            direct + c["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"])
                rides.append((pickups[pickup], i, limit + tolerance))
        stops.append(Stop(travel, earliest, deadline, 60 * c["SERVICE_TIME"]))
        previous = node
    original_departure = max(0.0, stops[0].earliest - stops[0].travel)
    return Trip(tuple(stops), 60 * engine.distance[previous][0] / speed,
                (0.0, closing), 60 * c["MAX_TRIP_TIME"] + tolerance, tuple(rides)), original_departure, deliveries


def lateness(trips, deliveries, chains):
    pax, cargo = 0.0, 0.0
    for chain in chains:
        for i, (departure, starts, _) in chain:
            for j, passenger, deadline in deliveries[i]:
                ready = departure if j == 0 else starts[j - 1] + trips[i].stops[j - 1].service
                late = max(0.0, ready + trips[i].stops[j].travel - deadline)
                if passenger:
                    pax += late
                else:
                    cargo += late
    return [pax, cargo]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fleet-budgets", nargs="+", type=int, default=[])
    args = parser.parse_args()
    base = ROOT / "experiments/neural_confirmation_20261107/confirmation_v1"
    inputs = {}

    def sha(path):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        inputs[str(path.relative_to(ROOT))] = digest
        return digest

    def read(path):
        sha(path)
        return json.loads(path.read_text())

    plan = read(base / "plan.json")
    scenario = base / Path(plan["scenario"]).name
    if sha(scenario) != plan["scenario_sha256"]:
        raise ValueError("Frozen input hash mismatch")
    source = ROOT / "experiments/hard4_lns_20261106/route_engine.py"
    if sha(source) != plan["source_sha256"][str(source.relative_to(ROOT))]:
        raise ValueError("Frozen route evaluator hash mismatch")
    data = torch.load(scenario, map_location="cpu", weights_only=True)["data"]
    arms = {}
    screen = read(Path(__file__).with_name("fixed_trip_screen.json"))
    for arm in ("insertion_short", "insertion_strong", "service_first_1234", "learned_1234"):
        raw = read(base / "neural" / f"{arm}.json")["rows"] if not arm.startswith("insertion") else None
        records = []
        for i, sample in enumerate(data):
            engine = RouteEngine(sample, plan["physical_config"], plan["normalization_profile"])
            result = raw[i]["hybrid"] if raw is not None else read(base / "controls" / f"instance_{i}.json")[arm.split("_")[1]]
            routes = [tuple(route) for route in result["routes"]]
            cost = engine.cost(routes)
            if cost is None or cost["completed"] != result["audit"]["completed"]:
                raise ValueError(f"Original route audit mismatch for {arm}, instance {i}")
            orders = tuple(engine.route(route)["orders"] for route in routes)
            weights = tuple(map(len, orders))
            trips, departures, deliveries = zip(*(from_route(engine, route) for route in routes))
            closing = 60 * (engine.c["OPERATION_END"] - engine.c["OPERATION_START"])
            strict_envelopes = [departure_envelope(from_route(engine, route, 0.0)[0], closing) for route in routes]
            strict_infeasible = any(env is None for env in strict_envelopes)
            fixed_uses_tolerance = any(env is None or not env.earliest - 1e-8 <= d <= env.latest + 1e-8
                                       for env, d in zip(strict_envelopes, departures))
            for slot, turn in enumerate((0, 5, 10), start=1):
                fixed = minimum_fleet(trips, turn, closing + TIME_TOLERANCE_MINUTES, departures)
                flex = minimum_fleet(trips, turn, closing + TIME_TOLERANCE_MINUTES)
                if fixed is None or flex is None or len(flex) > len(fixed):
                    raise ValueError(f"Invalid fleet comparison for {arm}, instance {i}")
                if [len(trips), len(fixed)] != [screen[arm]["records"][i][0], screen[arm]["records"][i][slot]]:
                    raise ValueError("Fixed fleet does not match independent interval overlap check")
                records.append(dict(instance=i, turnaround_minutes=turn, trips=len(trips),
                                    fixed_uses_original_tolerance=fixed_uses_tolerance,
                                    at_least_one_route_strictly_infeasible=strict_infeasible,
                                    completed=cost["completed"], fixed_vehicles=len(fixed),
                                    flexible_vehicles=len(flex), fixed_lateness_minutes=lateness(trips, deliveries, fixed),
                                    flexible_lateness_minutes=lateness(trips, deliveries, flex),
                                    fixed_chains=fixed, flexible_chains=flex))
                if args.fleet_budgets:
                    comparisons = []
                    closing_with_tolerance = closing + TIME_TOLERANCE_MINUTES
                    for cap in sorted(set(args.fleet_budgets)):
                        def describe(chains):
                            served = sorted(order for chain in chains for j, _ in chain for order in orders[j])
                            pax = sum(engine.s["node_type"][order - 1] == 1 for order in served)
                            return dict(completed=len(served), passenger_completed=pax,
                                        cargo_completed=len(served) - pax, orders=served,
                                        vehicles=len(chains), trips=sum(map(len, chains)),
                                        lateness_minutes=lateness(trips, deliveries, chains), chains=chains)

                        limited_fixed = describe(select_trips(trips, weights, cap, turn,
                                                               closing_with_tolerance, departures))
                        limited_flex = describe(select_trips(trips, weights, cap, turn,
                                                              closing_with_tolerance))
                        if not limited_fixed["completed"] <= limited_flex["completed"] <= cost["completed"]:
                            raise ValueError("Invalid fixed-fleet coverage comparison")
                        for limited, complete_plan in ((limited_fixed, fixed), (limited_flex, flex)):
                            if limited["vehicles"] > cap or (limited["completed"] == cost["completed"]) != (len(complete_plan) <= cap):
                                raise ValueError("Selection is inconsistent with the all-trip fleet minimum")
                        comparisons.append(dict(vehicle_limit=cap, fixed=limited_fixed, flexible=limited_flex))
                    records[-1]["fixed_fleet_selection"] = comparisons
        summary = []
        for turn in (0, 5, 10):
            rows = [r for r in records if r["turnaround_minutes"] == turn]
            summary.append(dict(turnaround_minutes=turn, cases=len(rows),
                                mean_trips=statistics.mean(r["trips"] for r in rows),
                                mean_fixed_vehicles=statistics.mean(r["fixed_vehicles"] for r in rows),
                                mean_flexible_vehicles=statistics.mean(r["flexible_vehicles"] for r in rows),
                                cases_fewer_vehicles=sum(r["flexible_vehicles"] < r["fixed_vehicles"] for r in rows),
                                cases_fixed_uses_original_tolerance=sum(r["fixed_uses_original_tolerance"] for r in rows),
                                cases_with_strictly_infeasible_route=sum(r["at_least_one_route_strictly_infeasible"] for r in rows),
                                mean_lateness_change_minutes=[
                                    statistics.mean(r["flexible_lateness_minutes"][j] - r["fixed_lateness_minutes"][j]
                                                    for r in rows) for j in (0, 1)]))
        arms[arm] = dict(summary=summary, records=records)
    for name in ("fleet_timing.py", "chain_timing.py", "run_fleet_screen.py"):
        sha(Path(__file__).with_name(name).resolve())
    report = dict(scope="Exploratory reused N50 data. Exact minimum fleet conditional on fixed visit sequences and earliest service.",
                  lateness_scope="Passenger and cargo raw arrival lateness minutes for the returned fleet-minimizing schedule. No secondary lateness optimization.",
                  sample_count=len(data), torch_version=torch.__version__, scipy_version=scipy.__version__,
                  original_physical_time_tolerance_minutes=TIME_TOLERANCE_MINUTES,
                  selection_scope="When requested, maximize completed orders within each original disjoint trip pool under a fixed fleet cap. Ties prefer fewer vehicles and then fewer trips.",
                  arms=arms, input_sha256=inputs)
    with args.output.open("x") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({arm: r["summary"] for arm, r in arms.items()}, indent=2))


if __name__ == "__main__":
    main()
