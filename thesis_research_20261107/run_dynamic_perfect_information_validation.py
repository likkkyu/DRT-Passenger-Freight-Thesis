"""Run the frozen 16-case N=8 perfect-information validation."""

import hashlib
import json
import signal
import time
from pathlib import Path

import torch

from audit_dynamic_events import audit_dynamic_log
from audit_joint import audit as audit_offline
from dynamic_events import DynamicSimulator
from dynamic_perfect_information import certify_full_coverage_four_plus_four
from paired_fleet_study import C, PROFILE, ROOT, scenarios
from run_dynamic_perfect_information_preflight import (release_protocol,
                                                       serializable_chains)
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints


HERE = Path(__file__).resolve().parent
OUT = HERE / "dynamic_perfect_information_validation_v1"
DEV_CASES = HERE / "dynamic_perfect_information_ceiling_v2" / "cases.pt"
PROTOCOL = HERE / "dynamic_perfect_information_validation_protocol_20261110.md"
SEED = 94820113


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    OUT.mkdir()
    sources = [Path(__file__), PROTOCOL,
               HERE / "dynamic_perfect_information.py",
               HERE / "run_dynamic_perfect_information_preflight.py",
               HERE / "dynamic_events.py", HERE / "dynamic_suffix.py",
               HERE / "threshold_model.py", HERE / "fleet_timing.py",
               HERE / "chain_timing.py", HERE / "audit_joint.py",
               HERE / "audit_dynamic_events.py", Path(scenarios.__file__)]
    protocol = dict(
        scope="16-case N=8 perfect-information ceiling validation",
        cases=16, n=8, seed=SEED, development_cases_sha256=sha(DEV_CASES),
        dynamic_share=0.5, lead_minutes=[60.0, 150.0],
        answer_window_minutes=45.0, caps=[1, 2],
        policies=["locked", "insertion", "resequence"],
        admission="hold_50", scheduling="earliest", plan_pool_size=4,
        minimum_orders=4, turnaround_minutes=5.0,
        bootstrap=dict(seed=8162110, resamples=10000,
                       method="paired instance percentile",
                       interval="pointwise, no multiplicity adjustment"),
        per_instance_timeout_seconds=60,
        source_sha256={str(path.relative_to(ROOT)): sha(path)
                       for path in sources})
    (OUT / "protocol.json").write_text(json.dumps(protocol, indent=2))
    snapshot = OUT / "source_snapshot"
    for path in sources:
        target = snapshot / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    bundle = scenarios.make(n=8, samples=16, seed=SEED)
    scenarios.save(bundle, OUT / "cases.pt")
    _, new_ids = fingerprints(OUT / "cases.pt")
    _, dev_ids = fingerprints(DEV_CASES)
    disjoint = not bool(new_ids & dev_ids)
    if not disjoint:
        raise ValueError("validation reused a development instance")
    torch.set_num_threads(1)
    exact_count = online_count = 0
    try:
        with (OUT / "exact_rows.jsonl").open("x") as exact_file, \
                (OUT / "online_rows.jsonl").open("x") as online_file:
            for instance, sample in enumerate(bundle["data"]):
                signal.signal(
                    signal.SIGALRM,
                    lambda *_: (_ for _ in ()).throw(
                        TimeoutError("60-second per-instance validation cap")))
                signal.alarm(60)
                releases, latest, reservation = release_protocol(
                    sample, instance)
                deadlines = {
                    order: min(latest[order], release + 45.0)
                    for order, release in releases.items()}
                exact_by_cap = {}
                start_instance = time.monotonic()
                for cap in (1, 2):
                    started = time.monotonic()
                    exact = certify_full_coverage_four_plus_four(
                        sample, releases, C, PROFILE, cap, 5.0)
                    row = dict(
                        instance=instance, cap=cap, status=exact["status"],
                        completed=exact["completed"],
                        explored_search_nodes=exact[
                            "explored_search_nodes"],
                        feasible_trip_routes=exact["feasible_trip_routes"],
                        feasible_four_order_subsets=exact[
                            "feasible_four_order_subsets"],
                        certificate_seconds=time.monotonic() - started,
                        releases=releases,
                        reservation_orders=reservation)
                    if exact["status"] == "optimal_ceiling_certified":
                        orders, delays = audit_offline(
                            exact["adjusted_sample"], C, exact["routes"],
                            exact["chains"], cap, 5.0, 4)
                        if orders != list(range(1, 9)):
                            raise AssertionError("offline ceiling audit failed")
                        row.update(
                            orders=orders, vehicles=exact["vehicles"],
                            trips=exact["trips"], routes=exact["routes"],
                            chains=serializable_chains(exact["chains"]),
                            lateness_minutes=delays)
                    exact_file.write(
                        json.dumps(row, separators=(",", ":")) + "\n")
                    exact_file.flush()
                    exact_count += 1
                    exact_by_cap[cap] = row

                for cap in (1, 2):
                    for policy in ("locked", "insertion", "resequence"):
                        engine = ThresholdEngine(
                            sample, C, PROFILE, 4, vehicles=9)
                        started = time.monotonic()
                        simulator = DynamicSimulator(
                            engine, releases, [() for _ in range(cap)],
                            policy, minimum_orders=4, turnaround=5.0,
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
                        certified = (exact_by_cap[cap]["status"]
                                     == "optimal_ceiling_certified")
                        row = dict(
                            instance=instance, cap=cap, policy=policy,
                            completed=completed,
                            perfect_information_status=exact_by_cap[cap][
                                "status"],
                            perfect_information_completed=(
                                8 if certified else None),
                            perfect_information_gap=(
                                8 - completed if certified else None),
                            algorithm_seconds=elapsed, releases=releases,
                            answer_deadlines=deadlines,
                            reservation_orders=reservation,
                            audit=audited, log=log)
                        online_file.write(
                            json.dumps(row, separators=(",", ":")) + "\n")
                        online_file.flush()
                        online_count += 1
                signal.alarm(0)
                print(json.dumps(dict(
                    instance=instance + 1, total=16,
                    seconds=time.monotonic() - start_instance,
                    certified=sum(exact_by_cap[cap]["status"]
                                  == "optimal_ceiling_certified"
                                  for cap in (1, 2)))), flush=True)
    except BaseException as exc:
        (OUT / "failure.json").write_text(json.dumps(dict(
            status="failed", error=repr(exc), exact_rows=exact_count,
            online_rows=online_count), indent=2))
        raise
    finally:
        signal.alarm(0)
    exact_rows = [json.loads(line) for line in
                  (OUT / "exact_rows.jsonl").read_text().splitlines()]
    online_rows = [json.loads(line) for line in
                   (OUT / "online_rows.jsonl").read_text().splitlines()]
    certified = sum(row["status"] == "optimal_ceiling_certified"
                    for row in exact_rows)
    summary = dict(
        status="completed", exact_layers=len(exact_rows),
        certified_layers=certified,
        unresolved_layers=len(exact_rows) - certified,
        online_trajectories=len(online_rows),
        development_instances_disjoint=disjoint,
        complete_analysis_authorized=(certified == 32),
        cases_sha256=sha(OUT / "cases.pt"),
        exact_rows_sha256=sha(OUT / "exact_rows.jsonl"),
        online_rows_sha256=sha(OUT / "online_rows.jsonl"),
        protocol_sha256=sha(OUT / "protocol.json"))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
