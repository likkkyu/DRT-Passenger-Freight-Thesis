"""Same algorithm, common cap and search budgets for road-based co-transport.

Primary: matched acceptance set and identical feasible starting routes, with
homogeneous trips required in one arm and relaxed in the other. Secondary:
all-request arms initialized independently with the same insertion algorithm.
"""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import sys
import time

import torch
from run_counterfactual import ROOT, DEFAULT_POOL, DEFAULT_MANIFEST, DEFAULT_PLAN, subset_sample
from greedy_hard4 import make_start
from road_route_engine import RoadRouteEngine
from search import solve

sys.path.insert(0, str(ROOT / "experiments/audit_v2_20261126"))
from validated_audit import audit_routes


class SeparatedEngine(RoadRouteEngine):
    """Same full-instance routing and costs, with no mixed-type trip."""

    def route(self, nodes):
        if len({self.s["node_type"][node-1] for node in nodes}) > 1:
            return None
        return super().route(nodes)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def served(routes, n):
    return sorted({node-1 for route in routes for node in route if node <= n})


def evaluate(sample, config, profile, cap, separate, seconds, start=None):
    cls = SeparatedEngine if separate else RoadRouteEngine
    engine = cls(sample, config, profile, vehicles=cap)
    initial = make_start(engine) if start is None else [tuple(route) for route in start]
    initial_cost = engine.cost(initial)
    assert initial_cost is not None
    result = solve(engine, initial, seed=1234, seconds=seconds, max_iterations=1000)
    checked = audit_routes(sample, result["routes"], config, vehicles=cap)
    assert checked["valid"] and checked["completed"] == result["cost"]["completed"]
    assert result["cost"]["objective"] <= initial_cost["objective"] + 1e-8
    if separate:
        assert all(len({engine.s["node_type"][node-1] for node in route}) == 1
                   for route in result["routes"])
    return dict(routes=result["routes"], accepted=served(result["routes"], engine.n), audit=checked,
                cost=result["cost"], initial_cost=initial_cost, search_seconds=result["seconds"],
                iterations=result["iterations"])


def remap_routes(routes, keep, old_n):
    new_n = len(keep)
    mapping = {old+1: new+1 for new, old in enumerate(keep)}
    mapping.update({old_n+old+1: new_n+new+1 for new, old in enumerate(keep)})
    return [tuple(mapping[node] for node in route) for route in routes]


def run_case(sample, config, profile, seconds):
    n = int(sample["n_orders"])
    cap = (n+5)//6
    separate = evaluate(sample, config, profile, cap, True, seconds)
    shared = evaluate(sample, config, profile, cap, False, seconds)
    keep = separate["accepted"]
    if not keep:
        raise ValueError("Separated start served no orders; matched-service arm undefined")
    matched_sample = subset_sample(sample, keep)
    common = remap_routes(separate["routes"], keep, n)
    matched_separate = evaluate(matched_sample, config, profile, cap, True, seconds, common)
    matched_shared = evaluate(matched_sample, config, profile, cap, False, seconds, common)
    for method in (matched_separate, matched_shared):
        assert method["accepted"] == list(range(len(keep))), "Matched acceptance changed"
    assert matched_separate["initial_cost"] == matched_shared["initial_cost"]
    return dict(cap=cap, all_requests=dict(separated=separate, shared=shared),
                matched_orders=keep, matched_common_start=common,
                matched=dict(separated=matched_separate, shared=matched_shared))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=3.)
    parser.add_argument("--limit", type=int, help="Pilot only")
    parser.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args()
    if not 0 < args.seconds <= 10 or args.timeout <= 0:
        raise ValueError("Finite positive computational budget required")
    torch.set_num_threads(1)
    pool_hash = digest(DEFAULT_POOL)
    assert json.loads(DEFAULT_MANIFEST.read_text())["sha256"] == pool_hash
    data = torch.load(DEFAULT_POOL, map_location="cpu", weights_only=True)["data"]
    plan = json.loads(DEFAULT_PLAN.read_text())
    config, profile = plan["physical_config"], plan["normalization_profile"]
    data = data[:args.limit] if args.limit else data
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = dict(
        purpose="pilot" if args.limit else "matched-counterfactual on all archived road scenarios",
        test_pool_sha256=pool_hash, cases=len(data), search_seconds_per_arm=args.seconds,
        seed=1234, cap="common ceil(original N/6)", hard_minimum=4,
        primary="same separated accepted set, identical separated starting plan, each arm gets identical additional LNS wall-clock allowance",
        secondary="full requests; each arm uses same insertion implementation and identical LNS allowance",
        energy="same load-dependent electric model in both arms; carbon conversion secondary",
        sources={str(p.relative_to(ROOT)): digest(p) for p in [
            Path(__file__).resolve(), ROOT/"experiments/shenzhen_low_carbon_20261119/run_counterfactual.py",
            ROOT/"experiments/shenzhen_real_road_20261112/road_route_engine.py",
            ROOT/"experiments/shenzhen_real_road_20261112/greedy_hard4.py",
            ROOT/"experiments/hard4_lns_20261106/search.py",
            ROOT/"experiments/audit_v2_20261126/validated_audit.py",
            ROOT/"experiments/shenzhen_real_road_20261112/road_audit.py", DEFAULT_PLAN,
        ]})
    (args.output/"protocol.json").write_text(json.dumps(protocol, indent=2))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("matched counterfactual timeout")))
    signal.alarm(args.timeout)
    began = time.monotonic()
    count = 0
    try:
        for i, sample in enumerate(data):
            row = run_case(sample, config, profile, args.seconds)
            row["instance"] = i
            (args.output/f"instance_{i:03d}.json").write_text(json.dumps(row, indent=2, allow_nan=False))
            count += 1
            m = row["matched"]
            print(f"{count}/{len(data)} matched={len(row['matched_orders'])} "
                  f"VKT change={m['shared']['cost']['distance']-m['separated']['cost']['distance']:.3f} "
                  f"elapsed={time.monotonic()-began:.1f}s", flush=True)
    except BaseException as error:
        (args.output/"status.json").write_text(json.dumps(dict(status="failed", cases=count, error=repr(error))))
        raise
    else:
        (args.output/"status.json").write_text(json.dumps(dict(status="completed", cases=count, seconds=time.monotonic()-began)))
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    main()
