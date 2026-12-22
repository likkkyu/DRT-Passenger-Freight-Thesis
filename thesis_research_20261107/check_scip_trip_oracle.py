"""Verify exact SCIP and DP against each other on development pools."""

import argparse
import json
from pathlib import Path

from chain_timing import Stop, Trip
from paired_fleet_study import C, PROFILE, Scheduler, RouteEngine, rank_plan, served_ids, torch
from scip_trip_oracle import solve_trip_pool


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    samples = torch.load(args.pilot / "cases.pt", weights_only=True, map_location="cpu")["data"]
    rows = [json.loads(line) for line in (args.pilot / "rows.jsonl").read_text().splitlines()]
    results = []
    for row in rows:
        i, cap = row["instance"], row["cap"]
        engine = RouteEngine(samples[i], C, PROFILE)
        scheduler = Scheduler(engine, cap, 5)
        pool = [tuple(route) for route in row["pool"]]
        plan = scheduler.schedule(pool, subset=True)
        order_sets = [engine.route(route)["orders"] for route in pool]
        exact = solve_trip_pool([scheduler.trips[route] for route in pool], order_sets, cap, 5, scheduler.closing)
        if exact["status"] != "optimal" or exact["score"] != list(rank_plan(engine, plan)):
            raise ValueError((i, cap, exact, rank_plan(engine, plan)))
        results.append(dict(instance=i, cap=cap, trips=len(pool), **exact))
    # The two best individually weighted trips overlap. The optimal choice
    # trades one for a disjoint trip and chains both on a single vehicle.
    early = Trip((Stop(1, 1, 1, 1),), 2, (0, 0), 4)
    late = Trip((Stop(1, 6, 6, 1),), 2, (5, 5), 4)
    exact = solve_trip_pool([early, late, late], [(1, 2, 3, 4, 5), (1, 6, 7, 8, 9), (10, 11, 12, 13)],
                            1, 1, 10)
    if exact["status"] != "optimal" or exact["score"] != [9, -1, -2]:
        raise ValueError(exact)
    with args.output.open("x") as f:
        json.dump(dict(comparisons=results, overlapping_order_case=exact), f, indent=2)
    print(f"{len(results)} SCIP optima match DP; overlapping order case passed")


if __name__ == "__main__":
    main()
