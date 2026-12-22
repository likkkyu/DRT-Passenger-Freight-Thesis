"""Paired fresh-instance comparison of deferred and in-search fleet checks."""

import argparse
import hashlib
import json
import random
import signal
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from audit_joint import audit
from fleet_timing import minimum_fleet, select_trips
from run_fleet_screen import ROOT, RouteEngine, TIME_TOLERANCE_MINUTES, from_route
from route_engine import split_actions
from search import SearchTimeout, insertion_options, repair

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments/min_dispatch_hard_20261106"))
from strict_insertion import C, PROFILE, SNAP, make_start, torch

sys.path.insert(0, str(SNAP / "experiments/sensitivity_20261030"))
import scenarios


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def served_ids(engine, routes):
    return sorted(x for route in routes for x in engine.route(route)["orders"])


class Scheduler:
    def __init__(self, engine, cap, turnaround):
        self.engine = engine
        self.cap = cap
        self.turnaround = turnaround
        c = engine.c
        self.closing = 60 * (c["OPERATION_END"] - c["OPERATION_START"]) + TIME_TOLERANCE_MINUTES
        self.trips = {}

    def schedule(self, routes, subset=False):
        trips = []
        for route in routes:
            if route not in self.trips:
                self.trips[route] = from_route(self.engine, route)[0]
            trips.append(self.trips[route])
        if subset:
            chains = select_trips(tuple(trips), tuple(len(r) // 2 for r in routes), self.cap,
                                 self.turnaround, self.closing)
        else:
            chains = minimum_fleet(tuple(trips), self.turnaround, self.closing)
            if chains is None or len(chains) > self.cap:
                return None
        indices = sorted(j for chain in chains for j, _ in chain)
        position = {j: i for i, j in enumerate(indices)}
        return [routes[j] for j in indices], [[(position[j], clock) for j, clock in chain] for chain in chains]


def rank_plan(engine, plan):
    routes, chains = plan
    return len(served_ids(engine, routes)), -len(chains), -len(routes)


def improve(engine, scheduler, initial, seed, seconds, steps, joint):
    """Same operators and budget; only the intermediate ranking differs."""
    start = time.monotonic()
    deadline = start + seconds
    rng = random.Random(seed)

    def evaluate(routes):
        cost = engine.cost(routes)
        if cost is None:
            return None
        if joint:
            plan = scheduler.schedule(routes)
            if plan is None:
                return None
            return (*rank_plan(engine, plan), -cost["objective"]), plan
        return (cost["completed"], -cost["objective"]), None

    routes, _ = initial
    best = evaluate(routes)
    evaluations = completed_steps = 0
    try:
        for step in range(steps):
            if time.monotonic() >= deadline or sum(len(r) // 2 for r in routes) == engine.n:
                break
            unserved = set(range(1, engine.n + 1)).difference(served_ids(engine, routes))
            winner, best_routes = best, routes
            if step % 2 == 0:
                for order in sorted(unserved):
                    for _, index, replacement in insertion_options(engine, routes, order, deadline):
                        if time.monotonic() >= deadline:
                            raise SearchTimeout()
                        if index == len(routes):
                            continue
                        candidate = routes.copy()
                        candidate[index] = replacement
                        trial = evaluate(candidate)
                        evaluations += 1
                        if trial is not None and trial[0] > winner[0]:
                            winner, best_routes = trial, candidate
                    if winner is not best:
                        break
            else:
                if not routes:
                    break
                index = rng.randrange(len(routes)) if step % 4 == 1 else min(range(len(routes)), key=lambda i: len(routes[i]))
                removed = {x for x in routes[index] if x <= engine.n}
                candidate = repair(engine, routes[:index] + routes[index + 1:], unserved | removed,
                                   rng, deadline, regret=step % 4 == 1)
                trial = evaluate(candidate)
                evaluations += 1
                if trial is not None and trial[0] > winner[0]:
                    winner, best_routes = trial, candidate
            best, routes = winner, best_routes
            completed_steps += 1
    except SearchTimeout:
        pass
    search_seconds = time.monotonic() - start
    finalize = time.monotonic()
    plan = best[1] if joint else scheduler.schedule(routes, subset=True)
    if rank_plan(engine, initial) >= rank_plan(engine, plan):
        plan = initial
    finalization_seconds = time.monotonic() - finalize
    return plan, dict(search_seconds=search_seconds, finalization_seconds=finalization_seconds,
                      evaluations=evaluations, steps=completed_steps)


def describe(sample, engine, plan, cap, turnaround):
    routes, chains = plan
    orders, late = audit(sample, engine.c, routes, chains, cap, turnaround, 4)
    if orders != served_ids(engine, routes):
        raise ValueError("Schedule certificate and route order sets disagree")
    pax = sum(engine.s["node_type"][i - 1] == 1 for i in orders)
    energy = sum(engine.route(route)["energy"] for route in routes)
    distance = sum(engine.route(route)["distance"] for route in routes)
    return dict(routes=routes, chains=chains, completed=len(orders), passenger_completed=pax,
                cargo_completed=len(orders) - pax, passenger_cargo_lateness_minutes=late,
                trips=len(routes), vehicles=len(chains), energy_cost=energy, distance=distance,
                declined=sorted(set(range(1, engine.n + 1)).difference(orders)))


def summarize(rows):
    result = []
    for cap in sorted({r["cap"] for r in rows}):
        group = [r for r in rows if r["cap"] == cap]
        diff = np.array([r["joint"]["completed"] - r["deferred"]["completed"] for r in group])
        rng = np.random.default_rng(8162049)
        means = rng.choice(diff, size=(10000, len(diff)), replace=True).mean(axis=1)
        arms = {}
        for key in ("initial", "deferred", "joint"):
            fields = ["completed", "passenger_completed", "cargo_completed", "trips", "vehicles", "energy_cost", "distance"]
            if key != "initial":
                fields += ["search_seconds", "finalization_seconds", "algorithm_seconds", "evaluations"]
            arms[key] = {field: statistics.mean(r[key][field] for r in group) for field in fields}
            arms[key]["lateness_minutes"] = [statistics.mean(r[key]["passenger_cargo_lateness_minutes"][j] for r in group)
                                              for j in (0, 1)]
        result.append(dict(cap=cap, cases=len(group), means=arms, mean_difference=float(diff.mean()),
                           pointwise_95_percent_interval=np.percentile(means, [2.5, 97.5]).tolist(),
                           wins=int(sum(diff > 0)), ties=int(sum(diff == 0)), losses=int(sum(diff < 0))))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    out = args.output
    out.mkdir(exist_ok=False)
    sources = [Path(__file__), Path(scenarios.__file__), HERE / "audit_joint.py", HERE / "fleet_timing.py",
               HERE / "chain_timing.py", HERE / "run_fleet_screen.py"]
    for directory, names in (("hard4_lns_20261106", ("search", "route_engine")),
                             ("min_dispatch_hard_20261106", ("strict_insertion", "bootstrap")),
                             ("mip_scip_20261106", ("insertion_start", "scip_selective", "validate"))):
        sources.extend(ROOT / "experiments" / directory / f"{name}.py" for name in names)
    plan = dict(scope="Paired CPU comparison on fresh N50 instances", seed=28947013 if args.pilot else 30860119,
                n=50, cases=3 if args.pilot else 32, caps=[5, 6, 7], turnaround=5,
                search_seconds=1., steps=8, search_seed=1234, minimum_orders=4, pilot=args.pilot,
                timeout_seconds=120 if args.pilot else 600, physical_config=C, normalization=PROFILE,
                primary="Paired joint minus deferred completed orders at F=5 and F=6; F=7 reference.",
                inference="Pointwise paired-instance bootstrap, fixed search seed, no multiplicity adjustment.",
                design="Same strict insertion, exact initial selection, operators and search budget. Deferred ranks by route-only objective after coverage and selects trips at end. Joint ranks feasible candidates by coverage, vehicles, trips, then route-only objective. Both retain initial solution as fallback. Arm order alternates.",
                source_sha256={str(p.relative_to(ROOT)): digest(p) for p in sources})
    (out / "protocol.json").write_text(json.dumps(plan, indent=2))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("Study total time limit")))
    signal.alarm(plan["timeout_seconds"])
    torch.set_num_threads(1)
    bundle = scenarios.make(n=plan["n"], samples=plan["cases"], seed=plan["seed"])
    if bundle["meta"]["excess_minutes"] != C["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"] or bundle["meta"]["total_ride_minutes"] != C["PASSENGER_MAX_RIDE_TIME_MINUTES"]:
        raise ValueError("Generator physical config mismatch")
    scenario = out / "cases.pt"
    scenarios.save(bundle, scenario)
    results = []
    with (out / "rows.jsonl").open("x") as raw:
        for i, sample in enumerate(bundle["data"]):
            start = time.monotonic()
            pool = split_actions(make_start(sample)["actions"], plan["n"])
            init_seconds = time.monotonic() - start
            for cap in plan["caps"]:
                engine = RouteEngine(sample, C, PROFILE)
                start = time.monotonic()
                initial = Scheduler(engine, cap, plan["turnaround"]).schedule(pool, subset=True)
                selection_seconds = time.monotonic() - start
                row = dict(instance=i, cap=cap, initialization_seconds=init_seconds,
                           selection_seconds=selection_seconds, pool=pool,
                           initial=describe(sample, engine, initial, cap, plan["turnaround"]))
                order = ("joint", "deferred") if (i + cap) % 2 else ("deferred", "joint")
                for key in order:
                    engine = RouteEngine(sample, C, PROFILE)
                    scheduler = Scheduler(engine, cap, plan["turnaround"])
                    candidate, timing = improve(engine, scheduler, initial, plan["search_seed"] + i,
                                                plan["search_seconds"], plan["steps"], joint=key == "joint")
                    result = describe(sample, engine, candidate, cap, plan["turnaround"])
                    if result["completed"] < row["initial"]["completed"]:
                        raise ValueError("Initial solution lost")
                    row[key] = dict(**result, **timing, algorithm_seconds=init_seconds + selection_seconds
                                    + timing["search_seconds"] + timing["finalization_seconds"])
                raw.write(json.dumps(row, separators=(",", ":")) + "\n")
                raw.flush()
                results.append(row)
            print(f"Instance {i + 1}/{plan['cases']} audited", flush=True)
    summary = dict(status="completed", audited_plans=3 * len(results), scenario_sha256=digest(scenario),
                   rows_sha256=digest(out / "rows.jsonl"), protocol_sha256=digest(out / "protocol.json"),
                   summary=summarize(results))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    signal.alarm(0)


if __name__ == "__main__":
    main()
