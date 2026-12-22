"""Verify saved multi-trip certificates directly against the original data."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
TIME_TOL = 0.006 + 1e-7
EPS = 1e-7


def audit(sample, config, routes, chains, cap, turnaround, minimum_orders):
    sample = {k: v.tolist() if hasattr(v, "tolist") else v for k, v in sample.items()}
    loc = [sample["depot"], *sample["loc"]]
    n = len(sample["loc"]) // 2
    op_start = config["OPERATION_START"]
    closing = (config["OPERATION_END"] - op_start) * 60
    service = config["SERVICE_TIME"] * 60
    travel_scale = 60 * config["AREA_SIZE"] / config["VEHICLE_SPEED"]

    def minutes(a, b):
        return math.dist(loc[a], loc[b]) * travel_scale

    if len(chains) > cap or any(not chain for chain in chains):
        raise ValueError("Fleet count or empty vehicle chain")
    indices = sorted(j for chain in chains for j, _ in chain)
    if indices != list(range(len(routes))):
        raise ValueError("Missing or duplicate trip index")
    seen, delays = set(), [0., 0.]
    for chain in chains:
        ready = 0.
        for rid, (departure, starts, returned) in chain:
            route = routes[rid]
            if (len(route) != len(starts) or not all(math.isfinite(t) for t in [departure, *starts, returned])
                    or not max(0., ready) - EPS <= departure <= closing + EPS):
                raise ValueError("Time certificate or turnaround")
            clock, previous = departure, 0
            opened, completed = {}, set()
            passengers = cargo = 0.
            for node, start in zip(route, starts):
                if not 1 <= node <= 2 * n:
                    raise ValueError("Invalid node")
                j = node - 1
                order = j % n + 1
                early, late = ((t - op_start) * 60 for t in sample["time_windows"][j])
                arrival = clock + minutes(previous, node)
                passenger = sample["node_type"][j] == 1
                if abs(start - max(arrival, early)) > EPS:
                    raise ValueError("Earliest service")
                if node <= n:
                    if order in seen or ((passenger or config["HARD_CARGO_PICKUP_TIMEWINDOW"])
                                         and start > late + TIME_TOL):
                        raise ValueError("Duplicate or late pickup")
                    seen.add(order)
                    opened[order] = start + service
                else:
                    if order not in opened:
                        raise ValueError("Unpaired delivery")
                    ride = start - opened.pop(order)
                    if passenger:
                        limit = min(config["PASSENGER_MAX_RIDE_TIME_MINUTES"],
                                    minutes(order, node) + config["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"])
                        if ride > limit + TIME_TOL:
                            raise ValueError("Passenger ride time")
                    delays[0 if passenger else 1] += max(0., arrival - late)
                    completed.add(order)
                passengers += sample["demand_passenger"][j]
                cargo += sample["demand_cargo"][j]
                if not (-1e-4 <= passengers <= 1 + 1e-4 and -1e-4 <= cargo <= 1 + 1e-4 and len(opened) <= 6):
                    raise ValueError("Capacity or simultaneous orders")
                clock, previous = start + service, node
            if opened or len(completed) < minimum_orders:
                raise ValueError("Unfulfilled pickup or trip minimum")
            if abs(returned - clock - minutes(previous, 0)) > EPS:
                raise ValueError("Return certificate")
            if returned > min(closing, departure + config["MAX_TRIP_TIME"] * 60) + TIME_TOL:
                raise ValueError("Closing or trip duration")
            ready = returned + turnaround
    return sorted(seen), delays


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    base = ROOT / "experiments/neural_confirmation_20261107/confirmation_v1"
    plan = json.loads((base / "plan.json").read_text())
    scenario = base / Path(plan["scenario"]).name
    digest = hashlib.sha256(scenario.read_bytes()).hexdigest()
    if digest != plan["scenario_sha256"]:
        raise ValueError("Scenario hash mismatch")
    samples = torch.load(scenario, map_location="cpu", weights_only=True)["data"]
    results = json.loads(args.report.read_text())
    rows = results["rows"]
    keys = {(row["instance"], row["vehicle_limit"]) for row in rows}
    expected = {(i, cap) for i in range(len(samples)) for cap in (5, 6, 7)}
    if keys != expected or len(rows) != len(keys):
        raise ValueError("Missing or duplicate plan")
    for row in rows:
        orders, delays = audit(samples[row["instance"]], plan["physical_config"], row["routes"],
                               row["chains"], row["vehicle_limit"], 5, 4)
        if (orders != row["orders"] or len(orders) != row["completed"]
                or len(row["chains"]) != row["vehicles"] or len(row["routes"]) != row["trips"]
                or any(abs(x - y) > EPS for x, y in zip(delays, row["lateness_minutes"]))):
            raise ValueError("Output metrics differ from certificate")
    print(json.dumps(dict(audited=len(rows), passed=len(rows), scenario_sha256=digest,
                          report_sha256=hashlib.sha256(args.report.read_bytes()).hexdigest()), indent=2))


if __name__ == "__main__":
    main()
