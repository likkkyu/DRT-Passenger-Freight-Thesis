"""Fleet-aware order reinsertion and destroy/repair on archived N50 instances."""

import argparse
import gzip
import hashlib
import json
import random
import statistics
import time
from pathlib import Path

import torch

from fleet_timing import minimum_fleet
from run_fleet_screen import ROOT, TIME_TOLERANCE_MINUTES, RouteEngine, from_route, lateness
from search import SearchTimeout, insertion_options, repair


def solve(engine, initial, cap, turnaround, seconds, seed):
    start = time.monotonic()
    deadline = start + seconds
    closing = 60 * (engine.c["OPERATION_END"] - engine.c["OPERATION_START"]) + TIME_TOLERANCE_MINUTES
    cache = {}
    rng = random.Random(seed)

    def assess(routes):
        if engine.cost(routes) is None:
            return None
        weights = sum(len(r) // 2 for r in routes)
        specs = [cache[r] if r in cache else cache.setdefault(r, from_route(engine, r)) for r in routes]
        trips = tuple(s[0] for s in specs)
        chains = minimum_fleet(trips, turnaround, closing)
        if chains is None or len(chains) > cap:
            return None
        late = lateness(trips, [s[2] for s in specs], chains)
        return dict(completed=weights, vehicles=len(chains), trips=len(routes),
                    lateness_minutes=late, chains=chains)

    def rank(value):
        return (value["completed"], -value["vehicles"], -value["trips"])

    routes = initial.copy()
    best = assess(routes)
    if best is None:
        raise ValueError("Initial selection cannot be scheduled")
    feasible_proposals = 0
    completed_iterations = 0
    try:
        for step in range(8):
            if time.monotonic() >= deadline or best["completed"] == engine.n:
                break
            ids = {node for route in routes for node in route if node <= engine.n}
            unserved = set(range(1, engine.n + 1)) - ids
            winner, candidate = best, routes
            if step % 2 == 0:
                for order in sorted(unserved):
                    for _, index, route in insertion_options(engine, routes, order, deadline):
                        if time.monotonic() >= deadline:
                            raise SearchTimeout()
                        if index == len(routes):
                            continue
                        trial = routes.copy()
                        trial[index] = route
                        value = assess(trial)
                        if value is not None:
                            feasible_proposals += 1
                            if rank(value) > rank(winner):
                                winner, candidate = value, trial
                                # One insertion can recover at most one order.
                                if winner["vehicles"] == best["vehicles"]:
                                    break
                    if winner is not best:
                        break
            else:
                # Remove one whole route, then rebuild from all unassigned pairs.
                # Alternate random removal with the route containing fewest orders.
                index = rng.randrange(len(routes)) if step % 4 == 1 and routes else None
                if index is None and routes:
                    index = min(range(len(routes)), key=lambda i: len(routes[i]))
                partial = [route for i, route in enumerate(routes) if i != index]
                pending = unserved | (set() if index is None else {x for x in routes[index] if x <= engine.n})
                trial = repair(engine, partial, pending, rng, deadline, regret=step % 4 == 1)
                value = assess(trial)
                if value is not None:
                    feasible_proposals += 1
                    if rank(value) > rank(winner):
                        winner, candidate = value, trial
            best, routes = winner, candidate
            completed_iterations += 1
    except SearchTimeout:
        pass
    served = sorted(order for route in routes for order in engine.route(route)["orders"])
    if len(set(served)) != best["completed"]:
        raise ValueError("Duplicate order or incomplete return certificate")
    return dict(**best, routes=routes, orders=served, elapsed=time.monotonic() - start,
                iterations=completed_iterations, feasible_proposals=feasible_proposals)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=1.)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 0 < args.seconds < float("inf"):
        parser.error("--seconds must be finite and positive")

    selection_path = Path(__file__).with_name("fleet_selection_v1.json.gz")
    with gzip.open(selection_path, "rt") as f:
        evidence = json.load(f)
    base = ROOT / "experiments/neural_confirmation_20261107/confirmation_v1"
    hashes = evidence["input_sha256"]

    def read_bytes(path):
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != hashes[str(path.relative_to(ROOT))]:
            raise ValueError(f"Evidence hash mismatch for {path}")
        return data

    plan = json.loads(read_bytes(base / "plan.json"))
    scenario = base / Path(plan["scenario"]).name
    read_bytes(scenario)
    data = torch.load(scenario, weights_only=True, map_location="cpu")["data"]
    read_bytes(ROOT / "experiments/hard4_lns_20261106/route_engine.py")
    read_bytes(Path(__file__).with_name("fleet_timing.py"))
    read_bytes(Path(__file__).with_name("run_fleet_screen.py"))
    rows = []
    for entry in evidence["arms"]["insertion_strong"]["records"]:
        if entry["turnaround_minutes"] != 5:
            continue
        i = entry["instance"]
        controls = json.loads(read_bytes(base / "controls" / f"instance_{i}.json"))
        routes = [tuple(r) for r in controls["strong"]["routes"]]
        for comparison in entry["fixed_fleet_selection"]:
            engine = RouteEngine(data[i], plan["physical_config"], plan["normalization_profile"])
            before = comparison["flexible"]
            indices = [j for chain in before["chains"] for j, _ in chain]
            initial = [routes[j] for j in sorted(indices)]
            if sorted(order for route in initial for order in engine.route(route)["orders"]) != before["orders"]:
                raise ValueError("Starting orders differ from the exact selection certificate")
            cap = comparison["vehicle_limit"]
            after = solve(engine, initial, cap, 5, args.seconds, 1234 + i)
            if after["completed"] < before["completed"] or after["vehicles"] > cap:
                raise ValueError("Joint proposal violated the fleet cap or lost served orders")
            rows.append(dict(instance=i, vehicle_limit=cap, baseline=before["completed"], **after))
        print(f"Instance {i + 1}/{len(data)}", flush=True)
    summary = []
    for cap in sorted({r["vehicle_limit"] for r in rows}):
        group = [r for r in rows if r["vehicle_limit"] == cap]
        summary.append(dict(vehicle_limit=cap, cases=len(group),
                            baseline=statistics.mean(r["baseline"] for r in group),
                            joint=statistics.mean(r["completed"] for r in group),
                            improved=sum(r["completed"] > r["baseline"] for r in group),
                            full_service=sum(r["completed"] == 50 for r in group),
                            mean_search_seconds=statistics.mean(r["elapsed"] for r in group),
                            max_search_seconds=max(r["elapsed"] for r in group)))
    metadata = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                (selection_path, Path(__file__), ROOT / "experiments/hard4_lns_20261106/search.py")}
    with args.output.open("x") as f:
        json.dump(dict(scope="Archived N50 development; starts with exact fixed-pool selection of strong LNS routes.",
                       budget_seconds=args.seconds, sha256=metadata, summary=summary, rows=rows), f, separators=(",", ":"))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
