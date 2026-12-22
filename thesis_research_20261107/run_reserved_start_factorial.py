"""Frozen N50 checkpoint on visible reservations, followed by paired online dispatch."""
import argparse
import json
from pathlib import Path
import sys

import torch
from torch.utils.data import default_collate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "experiments/audit_v2_20261126"))
from run_equal_budget import RouteEngine, make_start, setup, sha, solve, split_actions



def visible_sample(sample, orders):
    n = sample["n_orders"]
    idx = torch.tensor([i - 1 for i in orders] + [n + i - 1 for i in orders])
    nodes = torch.cat((torch.zeros(1, dtype=torch.long), idx + 1))
    return dict(depot=sample["depot"], n_orders=len(orders),
                pickup_delivery_pairs=torch.arange(len(orders)),
                pd_pair_mask=sample["pd_pair_mask"][nodes][:, nodes],
                **{key: sample[key][idx] for key in
                   ("loc", "node_type", "demand_passenger", "demand_cargo", "time_windows")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=32)
    parser.add_argument("--raw", action="store_true", help="Dispatch the audited construction without LNS")
    args = parser.parse_args()
    torch.set_num_threads(1)
    _, cfg, profile, specs, clear, kwargs, _ = setup(50)
    from dynamic_events import DynamicSimulator
    from audit_dynamic_events import audit_dynamic_log
    from verify_dynamic_trip_ledger import verify_trip_ledger
    from problem_mcvrptw_v2 import Config
    from evaluate_model import build_model_from_checkpoint
    from completion_guard import STATS
    seed, checkpoint, digest = next(row for row in specs if row[0] == 1234)
    assert sha(checkpoint) == digest
    ck = torch.load(checkpoint, map_location="cpu", weights_only=False)
    model = build_model_from_checkpoint(ck, torch.device("cpu"))
    model.load_state_dict(ck["model_state_dict"])
    model.eval()
    model.set_decode_type("greedy")
    archive = HERE / "dynamic_trip_threshold_factorial_20261127"
    protocol = json.loads((archive / "protocol.json").read_text())
    assert sha(archive / "cases.pt") == protocol["paired_case_sha256"]
    for k, value in protocol["config"].items():
        if k in cfg:
            assert cfg[k] == value, k
    data = torch.load(archive / "cases.pt", weights_only=True)["data"]
    args.output.mkdir(exist_ok=False)
    (args.output / "protocol.json").write_text(json.dumps(dict(
        cases_sha256=sha(archive / "cases.pt"), scenario_count=args.limit,
        checkpoint_sha256=digest, network_seed=seed, lns_seed=1234, lns_iterations=0 if args.raw else 50,
        physical_config=cfg, profile=profile, state_kwargs=kwargs,
        scripts={p.name: sha(p) for p in (Path(__file__), HERE / "dynamic_events.py")},
        primary="paired difference in D2-SP minus D1-SP dynamic completions across constructors",
        dispatch="prebooked first trips reserve their vehicle until physical departure; other visible requests remain pending",
        sample="reused threshold grid, post-hoc deterministic analysis"), indent=2))
    for i, sample in enumerate(data[:args.limit]):
        scene = json.loads((archive / f"synthetic_{i:03d}.json").read_text())
        releases = {int(k): v for k, v in scene["releases"].items()}
        deadlines = {int(k): v for k, v in scene["deadlines"].items()}
        orders = sorted(o for o, t in releases.items() if t == 0)
        assert orders == scene["reservation"]
        sub = visible_sample(sample, orders)
        Config.set_normalization_profile(len(orders), profile)
        # The frozen decoder computes ceil(n * ratio); every arm has five first-trip slots.
        Config.DEFAULT_NUM_VEHICLE_RATIO = 4.5 / len(orders)
        assert Config.HARD_VEHICLE_LIMIT
        clear()
        for key in STATS:
            STATS[key] = 0
        with torch.no_grad():
            cost, ll, pi = model(default_collate([sub]), return_pi=True, state_kwargs=kwargs)
        assert torch.isfinite(cost).all() and torch.isfinite(ll).all() and not STATS["failed_recoveries"]
        engines = [RouteEngine(sub, cfg, profile, vehicles=5) for _ in range(2)]
        starts = [split_actions(pi[0].tolist(), len(orders)), make_start(engines[1])]
        results = []
        for name, engine, routes in zip(("trained", "insertion"), engines, starts):
            assert engine.cost(routes) is not None
            if not args.raw:
                ans = solve(engine, routes, seed=1234, seconds=60., max_iterations=50)
                assert ans["iterations"] == 50
                routes = ans["routes"]
            assert engine.cost(routes) is not None
            mapped = [[orders[(j-1) % len(orders)] + (50 if j > len(orders) else 0)
                       for j in route] for route in routes if route]
            planned = mapped + [()] * (5-len(mapped))
            for policy in ("insertion", "resequence"):
                full = RouteEngine(sample, protocol["config"], profile, vehicles=5)
                sim = DynamicSimulator(full, releases, planned, policy, minimum_orders=4,
                    turnaround=5, answer_deadlines=deadlines, admission="hold_50",
                    plan_pool_size=1, scheduling="earliest", wait_for_initial_pickup=True)
                log = sim.run()
                audit = audit_dynamic_log(full, releases, log, 5, minimum_orders=4,
                                          turnaround=5, answer_deadlines=deadlines)
                trips, count = verify_trip_ledger(log, 50)
                assert count == len(audit["delivered"])
                first_legs = {(e["vehicle"], e["trip"]): e["time"] for e in log
                              if e["event"] == "leg_start" and e["source"] == 0}
                assert all(first_legs[e["vehicle"], e["trip"]] == e["time"] for e in log
                           if e["event"] == "trip_start")
                results.append(dict(constructor=name, policy=policy, routes=mapped,
                    dynamic=sum(releases[o]>0 for o in audit["delivered"]), completed=count,
                    trips=trips, log=log))
        (args.output / f"scene_{i:03}.json").write_text(json.dumps(results))
        print(i, flush=True)


if __name__ == "__main__":
    main()
