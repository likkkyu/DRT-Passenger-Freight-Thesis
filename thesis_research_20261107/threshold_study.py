"""Paired dispatch-threshold study under common physical and search settings."""

import argparse
import hashlib
import json
import signal
import statistics
import time
from pathlib import Path

import numpy as np

from audit_joint import audit
from paired_fleet_study import C, PROFILE, ROOT, scenarios, torch
from threshold_model import ThresholdEngine, exact_pool_selection, rebuild, search_threshold
from verify_paired_fleet import fingerprints

HERE = Path(__file__).resolve().parent
MINIMA = (1, 2, 4, 6)
CAPS = (5, 6)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(sample, engine, plan, cap, turnaround):
    routes, chains = plan
    orders, late = audit(sample, engine.c, routes, chains, cap, turnaround, engine.minimum_orders)
    passengers = sum(engine.s["node_type"][i - 1] == 1 for i in orders)
    loads = [len(r) // 2 for r in routes]
    if len(orders) != sum(loads) or engine.cost(routes) is None:
        raise ValueError("Fleet certificate and route engine disagree")
    empty_distance = 0.
    for route in routes:
        active, previous = 0, 0
        for node in route:
            if active == 0:
                empty_distance += engine.distance[previous][node]
            active += 1 if node <= engine.n else -1
            previous = node
        empty_distance += engine.distance[previous][0]
    return dict(completed=len(orders), passenger_completed=passengers, cargo_completed=len(orders) - passengers,
                vehicles=len(chains), trips=len(routes), orders_per_trip=loads, empty_km=empty_distance,
                passenger_lateness_minutes=late[0], cargo_lateness_minutes=late[1],
                declined=sorted(set(range(1, engine.n + 1)) - set(orders)), routes=routes, chains=chains)


def aggregate(rows, demand):
    out = []
    for cap in CAPS:
        reference = {r["instance"]: r for r in rows if r["cap"] == cap and r["minimum"] == 4}
        for threshold in MINIMA:
            group = sorted((r for r in rows if r["cap"] == cap and r["minimum"] == threshold), key=lambda r: r["instance"])
            delta = np.array([r["plan"]["completed"] - reference[r["instance"]]["plan"]["completed"] for r in group])
            rng = np.random.default_rng(833571)
            means = rng.choice(delta, size=(10000, len(delta)), replace=True).mean(axis=1)
            fields = ("completed", "passenger_completed", "cargo_completed", "vehicles", "trips",
                      "empty_km", "passenger_lateness_minutes", "cargo_lateness_minutes")
            result = {k: statistics.mean(r["plan"][k] for r in group) for k in fields}
            loads = [q for r in group for q in r["plan"]["orders_per_trip"]]
            result.update(cap=cap, minimum=threshold, cases=len(group),
                          pool_only_mean_completed=statistics.mean(r["pool_only"]["completed"] for r in group),
                          mean_total_seconds=statistics.mean(r["total_seconds"] for r in group),
                          fleet_trip_weighted_mean_load=statistics.mean(loads) if loads else None,
                          full_service_cases=sum(r["plan"]["completed"] == 50 for r in group),
                          cases_reaching_90_percent=sum(r["plan"]["completed"] >= 45 for r in group),
                          passenger_service_rate=sum(r["plan"]["passenger_completed"] for r in group) / demand[0],
                          cargo_service_rate=sum(r["plan"]["cargo_completed"] for r in group) / demand[1],
                          paired_difference_vs_4=float(delta.mean()),
                          pointwise_interval_vs_4=np.percentile(means, [2.5, 97.5]).tolist(),
                          wins_vs_4=int(sum(delta > 0)), ties_vs_4=int(sum(delta == 0)), losses_vs_4=int(sum(delta < 0)))
            out.append(result)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    p = args.output
    p.mkdir(exist_ok=False)
    sources = [Path(__file__), HERE / "threshold_model.py", HERE / "audit_joint.py", HERE / "fleet_timing.py",
               HERE / "chain_timing.py", HERE / "paired_fleet_study.py", HERE / "verify_paired_fleet.py",
               Path(scenarios.__file__), ROOT / "experiments/hard4_lns_20261106/search.py",
               ROOT / "experiments/hard4_lns_20261106/route_engine.py"]
    plan = dict(scope="Paired CPU study with a new common N50 set; heuristic pipeline plus exact fixed-pool control",
                case_seed=6250181 if args.pilot else 6250193, cases=3 if args.pilot else 32,
                caps=CAPS, minima=MINIMA, max_trips=9, turnaround_minutes=5, steps=8, search_seconds=1.,
                search_seed=9160, timeout_seconds=120 if args.pilot else 600, pilot=args.pilot,
                config=C, profile=PROFILE, source_sha256={str(q.relative_to(ROOT)): sha(q) for q in sources},
                ranking="Maximize completed orders, then minimize used vehicles and trips; objective on static timing ranks insertion positions only.",
                fixed_pool="Subset of common disjoint provisional trips whose load meets minimum; exact scheduling, no reorganization.",
                primary="Mean completed per instance; paired instance-level bootstrap against M=4, pointwise and unadjusted.",
                timing="Shared construction measured once; threshold-specific repair and scheduling setup and search included; audit excluded.",
                fleet_floor_metric="At least 45 of 50 total orders; descriptive scenario, not a mandated service standard.")
    (p / "protocol.json").write_text(json.dumps(plan, indent=2))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("Threshold study total time limit")))
    signal.alarm(plan["timeout_seconds"])
    torch.set_num_threads(1)
    bundle = scenarios.make(n=50, samples=plan["cases"], seed=plan["case_seed"])
    if (bundle["meta"]["excess_minutes"] != C["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"]
            or bundle["meta"]["total_ride_minutes"] != C["PASSENGER_MAX_RIDE_TIME_MINUTES"]):
        raise ValueError("Generator and engine config disagree")
    scenario_path = p / "cases.pt"
    scenarios.save(bundle, scenario_path)
    _, ids = fingerprints(scenario_path)
    archive = [
        HERE / "paired_confirmation_v1/cases.pt", HERE / "paired_pilot_v1/cases.pt",
        ROOT / "experiments/hard4_confirmation_20261106/confirmation_v1/common_n50_seed9416377.pt",
        ROOT / "experiments/neural_confirmation_20261107/confirmation_v1/common_n50_seed20711369.pt",
    ]
    if not args.pilot:
        archive.append(HERE / "threshold_pilot_v2/cases.pt")
        preflight = json.loads((archive[-1].parent / "summary.json").read_text())
        if preflight["status"] != "completed" or preflight["independently_audited"] != 2 * 3 * len(CAPS) * len(MINIMA):
            raise ValueError("Threshold preflight did not complete")
    for path in archive:
        if ids & fingerprints(path)[1]:
            raise ValueError(f"Repeated physical instance from {path}")
    rows = []
    with (p / "rows.jsonl").open("x") as raw:
        for i, sample in enumerate(bundle["data"]):
            start = time.monotonic()
            starter = ThresholdEngine(sample, C, PROFILE, 1, vehicles=plan["max_trips"])
            provisional = rebuild(starter, [], 0, float("inf"))
            common_seconds = time.monotonic() - start
            arms = [(f, m) for f in CAPS for m in MINIMA]
            for cap, minimum in arms[i % len(arms):] + arms[:i % len(arms)]:
                engine = ThresholdEngine(sample, C, PROFILE, minimum, vehicles=plan["max_trips"])
                fixed_pool = [r for r in provisional if len(r) // 2 >= minimum]
                baseline = exact_pool_selection(engine, fixed_pool, cap, plan["turnaround_minutes"], {})
                # Separate cache: building the exact control must not warm the measured heuristic.
                engine = ThresholdEngine(sample, C, PROFILE, minimum, vehicles=plan["max_trips"])
                candidate, timing = search_threshold(engine, provisional, cap, plan["turnaround_minutes"],
                                                      plan["search_seconds"], plan["search_seed"] + i, plan["steps"])
                before = describe(sample, engine, baseline, cap, plan["turnaround_minutes"])
                after = describe(sample, engine, candidate, cap, plan["turnaround_minutes"])
                if after["completed"] < before["completed"]:
                    raise ValueError("Reorganization lost exact fixed-pool coverage")
                row = dict(instance=i, cap=cap, minimum=minimum, pool_only=before, plan=after,
                           common_seconds=common_seconds, **timing, total_seconds=common_seconds
                           + timing["initialization_seconds"] + timing["search_seconds"])
                rows.append(row)
                raw.write(json.dumps(row, separators=(",", ":")) + "\n")
                raw.flush()
            for cap in CAPS:
                weights = {r["minimum"]: r["pool_only"]["completed"] for r in rows[-len(arms):] if r["cap"] == cap}
                if [weights[m] for m in MINIMA] != sorted(weights.values(), reverse=True):
                    raise ValueError("Fixed-pool optimum violates nested feasibility")
            print(f"Instance {i + 1}/{plan['cases']} audited", flush=True)
    pax = sum(int((s["node_type"][:50] == 1).sum()) for s in bundle["data"])
    demand = (pax, 50 * len(bundle["data"]) - pax)
    summary = dict(status="completed", scenarios=len(bundle["data"]), independently_audited=2 * len(rows),
                   checked_no_overlap_with=[str(q.relative_to(ROOT)) for q in archive],
                   scenario_sha256=sha(scenario_path), protocol_sha256=sha(p / "protocol.json"),
                   rows_sha256=sha(p / "rows.jsonl"), summary=aggregate(rows, demand))
    (p / "summary.json").write_text(json.dumps(summary, indent=2))
    signal.alarm(0)


if __name__ == "__main__":
    main()
