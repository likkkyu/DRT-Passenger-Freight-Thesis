"""Complete small-instance route generation and exact multi-trip optimization."""

import argparse
import hashlib
import json
from pathlib import Path

from audit_joint import audit
from paired_fleet_study import C, PROFILE
from scip_trip_oracle import solve_trip_pool
from threshold_model import ThresholdEngine, enumerate_small

HERE = Path(__file__).resolve().parent


def make_case(minutes):
    n = len(minutes)
    # Full load means one passenger at a time. Positive stop durations and
    # narrow windows make the route set small enough for complete enumeration.
    time_windows = [[(t / 60), (t + 0.05) / 60] for t in minutes]
    time_windows += [[t / 60, (t + 3) / 60] for t in minutes]
    sample = dict(depot=[0., 0.], loc=[[0., 0.]] * (2 * n), node_type=[1] * (2 * n),
                  time_windows=time_windows, demand_passenger=[1.] * n + [-1.] * n,
                  demand_cargo=[0.] * (2 * n))
    config = dict(C, OPERATION_START=0., OPERATION_END=1., SERVICE_TIME=1 / 60,
                  MAX_TRIP_TIME=19 / 60, PASSENGER_MAX_RIDE_TIME_MINUTES=2.,
                  PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=2.)
    return sample, config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    minima = (1, 2, 4, 6)
    cases = [
        ("two_groups", (2, 5, 8, 11, 34, 37, 40, 43), 5, ([8, 8, 8, 0], [8, 8, 8, 0])),
        ("tight_turnaround", (2, 5, 8, 11, 30, 33, 36, 39), 30, ([4, 4, 4, 0], [8, 8, 8, 0])),
        ("uneven_groups", (2, 5, 8, 33, 36, 39, 42, 45), 5, ([8, 8, 5, 0], [8, 8, 5, 0])),
        ("six_consecutive", (2, 5, 8, 11, 14, 17), 5, ([6, 6, 6, 6], [6, 6, 6, 6])),
    ]
    results = []
    for name, minutes, turnaround, expected in cases:
        sample, config = make_case(minutes)
        engine = ThresholdEngine(sample, config, PROFILE, 1)
        candidates, explored = enumerate_small(engine, 60.006)
        for cap in (1, 2):
            for threshold, target in zip(minima, expected[cap - 1]):
                eligible = [(r, t, o) for r, t, o in candidates if len(o) >= threshold]
                routes = [r for r, _, _ in eligible]
                result = solve_trip_pool([t for _, t, _ in eligible], [o for _, _, o in eligible],
                                         cap, turnaround, 60.006)
                if result["status"] != "optimal" or result["score"][0] != target:
                    raise ValueError((name, cap, threshold, result, target))
                indices = sorted(i for chain in result["chains"] for i, _ in chain)
                index_map = {i: j for j, i in enumerate(indices)}
                chains = [[(index_map[i], times) for i, times in chain] for chain in result["chains"]]
                selected = [routes[i] for i in indices]
                orders, late = audit(sample, config, selected, chains, cap, turnaround, threshold)
                if len(orders) != target:
                    raise ValueError("Independent raw-input audit disagrees with exact solution")
                results.append(dict(case=name, pickup_minutes=minutes, cap=cap, minimum=threshold,
                                    turnaround=turnaround, explored_prefixes=explored,
                                    candidate_routes=len(eligible), target=target, routes=selected,
                                    chains=chains, score=result["score"], status=result["status"],
                                    seconds=result["seconds"], late=late))
        print(f"{name}: {explored} prefixes, {len(candidates)} feasible trip sequences", flush=True)
    sources = [Path(__file__), HERE / "threshold_model.py", HERE / "fleet_timing.py",
               HERE / "scip_trip_oracle.py", HERE / "audit_joint.py"]
    with args.output.open("x") as f:
        json.dump(dict(checked=len(results), passed=len(results), rows=results,
                       source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}), f, indent=2)


if __name__ == "__main__":
    main()
