"""Run the frozen N=8 perfect-information development preflight."""

import hashlib
import json
import random
import signal
import time
from pathlib import Path

import torch

from audit_dynamic_events import audit_dynamic_log
from audit_joint import audit as audit_offline
from dynamic_events import DynamicSimulator
from dynamic_perfect_information import (enumerate_trip_candidates,
                                         select_exact)
from paired_fleet_study import C, PROFILE, ROOT, scenarios
from threshold_model import ThresholdEngine


HERE = Path(__file__).resolve().parent
OUT = HERE / "dynamic_perfect_information_preflight_v1"
PROTOCOL = HERE / "dynamic_perfect_information_protocol_20261110.md"
SEED = 73110821


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def release_protocol(sample, instance, dynamic_share=0.5,
                     lead_min=60.0, lead_max=150.0):
    plain = {key: value.tolist() if hasattr(value, "tolist") else value
             for key, value in sample.items()}
    n = int(plain["n_orders"])
    rng = random.Random(7731 + instance)
    reservation = set()
    for request_type in (1, 0):
        orders = [i + 1 for i, value in enumerate(plain["node_type"][:n])
                  if value == request_type]
        rng.shuffle(orders)
        reservation.update(
            orders[:round((1.0 - dynamic_share) * len(orders))])
    quantiles = {order: rng.random() for order in range(1, n + 1)}
    releases, latest = {}, {}
    for order in range(1, n + 1):
        deadline = ((plain["time_windows"][order - 1][1]
                     - C["OPERATION_START"]) * 60)
        latest[order] = deadline
        if order in reservation:
            releases[order] = 0.0
        else:
            upper = min(lead_max, deadline - 0.001)
            lower = min(lead_min, upper)
            lead = lower + quantiles[order] * (upper - lower)
            releases[order] = max(0.001, deadline - lead)
    return releases, latest, sorted(reservation)


def serializable_chains(chains):
    return [[[index, [departure, list(starts), returned]]
             for index, (departure, starts, returned) in chain]
            for chain in chains]


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    OUT.mkdir()
    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("30-minute hard cap")))
    signal.alarm(1800)
    torch.set_num_threads(1)
    sources = [Path(__file__), PROTOCOL,
               HERE / "dynamic_perfect_information.py",
               HERE / "dynamic_events.py", HERE / "dynamic_suffix.py",
               HERE / "threshold_model.py", HERE / "fleet_timing.py",
               HERE / "chain_timing.py", HERE / "audit_joint.py",
               HERE / "audit_dynamic_events.py", Path(scenarios.__file__)]
    protocol = dict(
        scope="N=8 exact perfect-information development preflight",
        evidence_scope="development only; not N50 optimality evidence",
        cases=2, n=8, seed=SEED, dynamic_share=0.5,
        lead_minutes=[60.0, 150.0], answer_window_minutes=45.0,
        caps=[1, 2], policies=["locked", "insertion", "resequence"],
        admission="hold_50", scheduling="earliest", plan_pool_size=4,
        minimum_orders=4, turnaround_minutes=5.0,
        oracle_objective="maximize completed, then minimize vehicles and trips",
        hard_timeout_seconds=1800,
        source_sha256={str(path.relative_to(ROOT)): sha(path)
                       for path in sources})
    (OUT / "protocol.json").write_text(json.dumps(protocol, indent=2))
    snapshot_root = OUT / "source_snapshot"
    for path in sources:
        target = snapshot_root / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())

    bundle = scenarios.make(n=8, samples=2, seed=SEED)
    scenarios.save(bundle, OUT / "cases.pt")
    online_rows, exact_rows = [], []
    for instance, sample in enumerate(bundle["data"]):
        releases, latest, reservation = release_protocol(sample, instance)
        deadlines = {
            order: min(latest[order], release + 45.0)
            for order, release in releases.items()}
        enumeration_start = time.monotonic()
        adjusted, oracle_engine, candidates, explored, closing = \
            enumerate_trip_candidates(sample, releases, C, PROFILE, 4)
        enumeration_seconds = time.monotonic() - enumeration_start
        if enumeration_seconds > 600:
            raise TimeoutError("per-instance enumeration exceeded 10 minutes")
        for cap in (1, 2):
            selection_start = time.monotonic()
            exact = select_exact(candidates, 8, cap, 5.0, closing)
            selection_seconds = time.monotonic() - selection_start
            chains = exact["chains"]
            orders, delays = audit_offline(
                adjusted, C, exact["routes"], chains, cap, 5.0, 4)
            if orders != exact["orders"] or len(orders) != exact["completed"]:
                raise AssertionError("offline audit differs from exact selector")
            exact_rows.append(dict(
                instance=instance, cap=cap, status=exact["status"],
                completed=exact["completed"], orders=orders,
                vehicles=exact["vehicles"], trips=exact["trips"],
                routes=exact["routes"], chains=serializable_chains(chains),
                lateness_minutes=delays,
                explored_search_nodes=explored,
                feasible_trip_routes=len(candidates),
                order_subsets=exact["subsets"],
                enumeration_seconds=enumeration_seconds,
                selection_seconds=selection_seconds,
                releases=releases, reservation_orders=reservation))

            for policy in ("locked", "insertion", "resequence"):
                engine = ThresholdEngine(
                    sample, C, PROFILE, 4, vehicles=9)
                started = time.monotonic()
                simulator = DynamicSimulator(
                    engine, releases, [() for _ in range(cap)], policy,
                    minimum_orders=4, turnaround=5.0,
                    answer_deadlines=deadlines, admission="hold_50",
                    plan_pool_size=4, scheduling="earliest")
                log = simulator.run()
                elapsed = time.monotonic() - started
                audited = audit_dynamic_log(
                    engine, releases, log, cap, minimum_orders=4,
                    turnaround=5.0, answer_deadlines=deadlines)
                if not audited["passed"]:
                    raise AssertionError("online event audit failed")
                completed = len(audited["delivered"])
                if completed > exact["completed"]:
                    raise AssertionError("online policy exceeds exact offline optimum")
                passenger = sum(
                    int(engine.s["node_type"][order - 1] == 1)
                    for order in audited["delivered"])
                online_rows.append(dict(
                    instance=instance, cap=cap, policy=policy,
                    completed=completed, passenger_completed=passenger,
                    cargo_completed=completed - passenger,
                    perfect_information_completed=exact["completed"],
                    perfect_information_gap=exact["completed"] - completed,
                    algorithm_seconds=elapsed, releases=releases,
                    answer_deadlines=deadlines,
                    reservation_orders=reservation, audit=audited, log=log))
        print(json.dumps(dict(
            instance=instance, explored=explored,
            feasible_trips=len(candidates),
            enumeration_seconds=enumeration_seconds)), flush=True)

    with (OUT / "exact_rows.jsonl").open("x") as handle:
        for row in exact_rows:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
    with (OUT / "online_rows.jsonl").open("x") as handle:
        for row in online_rows:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
    summary = dict(
        status="completed", exact_problems=len(exact_rows),
        online_trajectories=len(online_rows),
        exact_all_optimal=all(row["status"] == "optimal"
                              for row in exact_rows),
        all_online_bounded=all(row["perfect_information_gap"] >= 0
                               for row in online_rows),
        nonzero_gaps=sum(row["perfect_information_gap"] > 0
                         for row in online_rows),
        max_enumeration_seconds=max(
            row["enumeration_seconds"] for row in exact_rows),
        cases_sha256=sha(OUT / "cases.pt"),
        exact_rows_sha256=sha(OUT / "exact_rows.jsonl"),
        online_rows_sha256=sha(OUT / "online_rows.jsonl"),
        protocol_sha256=sha(OUT / "protocol.json"))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    signal.alarm(0)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
