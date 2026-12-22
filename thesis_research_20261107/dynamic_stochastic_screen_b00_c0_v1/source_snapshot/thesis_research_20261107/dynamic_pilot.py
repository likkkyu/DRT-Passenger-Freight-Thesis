"""Exploratory paired N50 pilot for D0/D1/D2/D3 dynamic controls."""

import argparse
import hashlib
import json
import random
import statistics
import time
from pathlib import Path

import numpy as np
import torch

from audit_dynamic_events import audit_dynamic_log
from dynamic_events import DynamicSimulator
from paired_fleet_study import C, PROFILE, ROOT, scenarios
from stochastic_travel import LognormalTravelField
from stochastic_scenario_guard import (ConditionalScenarioGuard,
                                       ScenarioGuardConfig)
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints


HERE = Path(__file__).resolve().parent
POLICIES = ("locked", "insertion", "resequence", "reassign")
ALL_POLICIES = POLICIES + (
    "onboard_resequence", "vehicle_onboard_resequence")
CAPS = (5, 6)
ANSWER_WINDOWS = (15.0, 45.0)
DYNAMIC_SHARES = (0.0, 0.25, 0.5, 0.75)
ALL_ADMISSIONS = ("immediate", "batch_first", "hold_25", "hold_50",
                  "hold_75", "deadline_hold", "critical_survival")
DEFAULT_ADMISSIONS = ("immediate", "batch_first", "deadline_hold")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def release_protocol(sample, instance, dynamic_share, release_scale=1.0,
                     lead_min=15.0, lead_max=45.0):
    plain = {key: value.tolist() if hasattr(value, "tolist") else value
             for key, value in sample.items()}
    rng = random.Random(7731 + instance)
    reservation = set()
    for request_type in (1, 0):
        orders = [i + 1 for i, value in enumerate(plain["node_type"][:50])
                  if value == request_type]
        rng.shuffle(orders)
        reservation.update(orders[:round((1.0 - dynamic_share) * len(orders))])
    lead_quantile = {order: rng.random() for order in range(1, 51)}
    releases = {}
    pickup_latest = {}
    for order in range(1, 51):
        latest = (plain["time_windows"][order - 1][1] - C["OPERATION_START"]) * 60
        pickup_latest[order] = latest
        if order in reservation:
            releases[order] = 0.0
        else:
            upper = min(lead_max, latest - 0.001)
            lower = min(lead_min, upper)
            lead = lower + lead_quantile[order] * (upper - lower)
            releases[order] = max(0.001, release_scale * (latest - lead))
    return releases, pickup_latest, sorted(reservation)


def describe(sample, policy, admission, slack_reserve, plan_pool_size, cap,
             answer_window, releases, deadlines, log, elapsed, audit,
             decision_timings, cross_reassign_timings,
             intentional_wait_minutes, scheduling,
             commitment_decisions=(), commitment_trace=(),
             commitment_guard=False, commitment_tolerance=0.006,
             commitment_guard_stats=None, commitment_budget=0.0):
    plain = {key: value.tolist() if hasattr(value, "tolist") else value
             for key, value in sample.items()}
    decisions = {row["order"]: row for row in log
                 if row["event"] in {"accept", "reject"}}
    if set(decisions) != set(releases):
        raise ValueError("one terminal answer per request is required")
    answer_times = [decisions[order]["time"] - releases[order]
                    for order in sorted(releases)]
    accepted_by_trip = {}
    for row in log:
        if row["event"] == "accept":
            accepted_by_trip.setdefault(row["trip"], []).append(row["order"])
    trip_loads = sorted(len(orders) for orders in accepted_by_trip.values())
    if trip_loads and min(trip_loads) < 4:
        raise ValueError("saved trip violates the hard-four dispatch rule")
    passengers = sum(plain["node_type"][order - 1] == 1
                     for order in audit["delivered"])
    reassignments = sum(row["event"] == "reassign" for row in log)
    decision_seconds = [row["seconds"] for row in decision_timings]
    cross_seconds = [row["seconds"] for row in cross_reassign_timings]
    commitment_seconds = [row["seconds"] for row in commitment_decisions]
    return dict(
        policy=policy, admission=admission, cap=cap, scheduling=scheduling,
        slack_reserve=slack_reserve, plan_pool_size=plan_pool_size,
        answer_window=answer_window,
        completed=len(audit["delivered"]), passenger_completed=passengers,
        cargo_completed=len(audit["delivered"]) - passengers,
        rejected=len(audit["rejected"]), trips=len(trip_loads),
        reassignments=reassignments,
        vehicles_used=len({row["vehicle"] for row in log
                           if row["event"] == "trip_start"}),
        orders_per_trip=trip_loads,
        mean_answer_minutes=statistics.mean(answer_times),
        p95_answer_minutes=float(np.percentile(answer_times, 95)),
        decision_calls=len(decision_seconds),
        mean_decision_seconds=(statistics.mean(decision_seconds)
                               if decision_seconds else 0.0),
        p95_decision_seconds=(float(np.percentile(decision_seconds, 95))
                              if decision_seconds else 0.0),
        max_decision_seconds=max(decision_seconds, default=0.0),
        cross_reassign_attempts=len(cross_seconds),
        mean_cross_reassign_seconds=(statistics.mean(cross_seconds)
                                     if cross_seconds else 0.0),
        p95_cross_reassign_seconds=(float(np.percentile(cross_seconds, 95))
                                    if cross_seconds else 0.0),
        max_cross_reassign_seconds=max(cross_seconds, default=0.0),
        commitment_assessments=len(commitment_decisions),
        commitment_pending=sum(row["action"] == "pending"
                               for row in commitment_decisions),
        commitment_last_chance_accepts=sum(
            row["action"] == "accept_last_chance"
            for row in commitment_decisions),
        commitment_deadline_accepts=sum(
            row["action"] == "accept_deadline"
            for row in commitment_decisions),
        max_commitment_candidates=max(
            (row["candidate_count"] for row in commitment_decisions),
            default=0),
        max_commitment_seconds=max(commitment_seconds, default=0.0),
        commitment_decisions=list(commitment_decisions),
        commitment_trace=list(commitment_trace),
        commitment_guard=bool(commitment_guard),
        commitment_tolerance=float(commitment_tolerance),
        commitment_budget=float(commitment_budget),
        commitment_guard_stats=dict(commitment_guard_stats or {}),
        intentional_wait_minutes=intentional_wait_minutes,
        algorithm_seconds=elapsed, events=len(log),
        releases={str(k): v for k, v in releases.items()},
        answer_deadlines={str(k): v for k, v in deadlines.items()},
        log=log)


def aggregate(rows, admissions, caps, dynamic_shares, answer_windows,
              policies):
    summary = []
    for cap in caps:
        for dynamic_share in dynamic_shares:
            for answer_window in answer_windows:
                for policy in policies:
                    for admission in admissions:
                        group = [row for row in rows
                                 if row["cap"] == cap
                                 and row["dynamic_share"] == dynamic_share
                                 and row["answer_window"] == answer_window
                                 and row["policy"] == policy
                                 and row["admission"] == admission]
                        summary.append(dict(
                            cap=cap, dynamic_share=dynamic_share,
                            answer_window=answer_window, policy=policy,
                            admission=admission, cases=len(group),
                            mean_completed=statistics.mean(
                                row["completed"] for row in group),
                            mean_passenger_completed=statistics.mean(
                                row["passenger_completed"] for row in group),
                            mean_cargo_completed=statistics.mean(
                                row["cargo_completed"] for row in group),
                            mean_trips=statistics.mean(
                                row["trips"] for row in group),
                            mean_reassignments=statistics.mean(
                                row["reassignments"] for row in group),
                            mean_answer_minutes=statistics.mean(
                                row["mean_answer_minutes"] for row in group),
                            mean_p95_decision_seconds=statistics.mean(
                                row["p95_decision_seconds"] for row in group),
                            max_decision_seconds=max(
                                row["max_decision_seconds"] for row in group),
                            mean_cross_reassign_attempts=statistics.mean(
                                row["cross_reassign_attempts"] for row in group),
                            max_cross_reassign_seconds=max(
                                row["max_cross_reassign_seconds"] for row in group),
                            mean_intentional_wait_minutes=statistics.mean(
                                row["intentional_wait_minutes"] for row in group),
                            mean_algorithm_seconds=statistics.mean(
                                row["algorithm_seconds"] for row in group)))
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scope", default=(
        "Exploratory mechanism pilot; not a confirmatory thesis result."))
    parser.add_argument("--admissions", nargs="+", choices=ALL_ADMISSIONS,
                        default=DEFAULT_ADMISSIONS)
    parser.add_argument("--cases", type=int, default=3)
    parser.add_argument("--case-seed", type=int, default=1187003)
    parser.add_argument("--cases-file", type=Path,
                        help="Use one audited common cases.pt instead of regenerating instances")
    parser.add_argument("--dynamic-shares", nargs="+", type=float,
                        default=DYNAMIC_SHARES)
    parser.add_argument("--caps", nargs="+", type=int, default=CAPS)
    parser.add_argument("--answer-windows", nargs="+", type=float,
                        default=ANSWER_WINDOWS)
    parser.add_argument("--policies", nargs="+", choices=ALL_POLICIES,
                        default=POLICIES)
    parser.add_argument("--slack-reserve", type=float)
    parser.add_argument("--plan-pool-size", type=int, default=1)
    parser.add_argument("--reassign-timing", choices=("immediate", "deadline"),
                        default="deadline")
    parser.add_argument("--scheduling", choices=("earliest", "mdw"),
                        default="earliest")
    parser.add_argument("--commitment-diagnostics", action="store_true",
                        help="Record first-promised and updated service times without changing decisions")
    parser.add_argument("--commitment-guard", action="store_true",
                        help="Protect first-promised pickup and delivery times under D2 resequencing")
    parser.add_argument("--commitment-tolerance", type=float, default=0.006,
                        help="Numerical minutes allowed above a first promise")
    parser.add_argument("--commitment-budget", type=float, default=0.0,
                        help="Published maximum adverse shift in minutes above numerical tolerance")
    parser.add_argument("--traffic-cv", type=float, default=0.0,
                        help="Coefficient of variation of mean-one lognormal execution travel")
    parser.add_argument("--traffic-correlation", type=float, default=0.5,
                        help="Share induced by the common departure-block shock")
    parser.add_argument("--traffic-block-minutes", type=float, default=30.0)
    parser.add_argument("--traffic-replications", type=int, default=1)
    parser.add_argument("--scenario-guard", action="store_true")
    parser.add_argument("--scenario-count", type=int, default=64)
    parser.add_argument("--scenario-minimum-successes", type=int, default=61)
    parser.add_argument("--scenario-maximum-active", type=int, default=8)
    parser.add_argument("--scenario-maximum-background", type=int, default=4)
    parser.add_argument("--scenario-time-limit", type=float, default=5.0)
    parser.add_argument("--scenario-risk-seed", type=int, default=20261112)
    parser.add_argument("--release-scale", type=float, default=1.0)
    parser.add_argument("--lead-min", type=float, default=15.0)
    parser.add_argument("--lead-max", type=float, default=45.0)
    args = parser.parse_args()
    out = args.output
    admissions = tuple(args.admissions)
    dynamic_shares = tuple(args.dynamic_shares)
    caps = tuple(args.caps)
    answer_windows = tuple(args.answer_windows)
    policies = tuple(args.policies)
    if (args.cases < 1 or any(not 0 <= value <= 1
                              for value in dynamic_shares)
            or not 0 < args.release_scale <= 1):
        raise ValueError("invalid cases or dynamic shares")
    if args.lead_min < 0 or args.lead_max < args.lead_min:
        raise ValueError("invalid dynamic lead range")
    if args.commitment_guard and set(policies) != {"resequence"}:
        raise ValueError("--commitment-guard requires only --policies resequence")
    if args.commitment_tolerance < 0:
        raise ValueError("commitment tolerance must be nonnegative")
    if args.commitment_budget < 0:
        raise ValueError("commitment budget must be nonnegative")
    if (args.traffic_cv < 0 or not 0 <= args.traffic_correlation <= 1
            or args.traffic_block_minutes <= 0
            or args.traffic_replications < 1):
        raise ValueError("invalid stochastic traffic configuration")
    if args.traffic_cv == 0 and args.traffic_replications != 1:
        raise ValueError("deterministic replay uses exactly one replication")
    if (args.scenario_guard
            and (not args.commitment_guard or set(policies) != {"resequence"}
                 or args.traffic_cv <= 0)):
        raise ValueError(
            "--scenario-guard requires stochastic guarded resequence")
    scenario_config = ScenarioGuardConfig(
        scenarios=args.scenario_count,
        minimum_successes=args.scenario_minimum_successes,
        maximum_active_candidates=args.scenario_maximum_active,
        maximum_background_candidates=args.scenario_maximum_background,
        time_limit_seconds=args.scenario_time_limit,
        risk_seed=args.scenario_risk_seed)
    out.mkdir(exist_ok=False)
    common_cases = args.cases_file.resolve() if args.cases_file else None
    if common_cases is not None and not common_cases.is_file():
        raise FileNotFoundError(common_cases)
    archives = sorted({path.resolve() for path in HERE.rglob("cases.pt")
                       if path.resolve() != (out / "cases.pt").resolve()})
    archives.extend(path.resolve() for path in (
        ROOT / "experiments/hard4_confirmation_20261106/confirmation_v1/common_n50_seed9416377.pt",
        ROOT / "experiments/neural_confirmation_20261107/confirmation_v1/common_n50_seed20711369.pt")
                    if path.is_file())
    archives = sorted(set(archives))
    common_sha256 = sha(common_cases) if common_cases is not None else None
    shared_case_archives = ([path for path in archives
                             if sha(path) == common_sha256]
                            if common_cases is not None else [])
    archives = [path for path in archives
                if path not in shared_case_archives]
    sources = [Path(__file__), HERE / "dynamic_events.py",
               HERE / "dynamic_suffix.py", HERE / "audit_dynamic_events.py",
               HERE / "verify_dynamic_pilot.py", HERE / "threshold_model.py",
               HERE / "stochastic_travel.py",
               HERE / "stochastic_scenario_guard.py",
               Path(scenarios.__file__)]
    source_sha256 = {str(path.relative_to(ROOT)): sha(path)
                     for path in sources}
    source_snapshot = {}
    for path in sources:
        relative = path.relative_to(ROOT)
        snapshot = out / "source_snapshot" / relative
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(path.read_bytes())
        source_snapshot[str(relative)] = str(snapshot.relative_to(out))
    if common_cases is None:
        bundle = scenarios.make(n=50, samples=args.cases,
                                seed=args.case_seed)
        scenarios.save(bundle, out / "cases.pt")
    else:
        bundle = torch.load(common_cases, map_location="cpu", weights_only=True)
        meta = bundle.get("meta", {})
        if (len(bundle.get("data", [])) != args.cases
                or meta.get("samples") != args.cases
                or meta.get("graph_size") != 50
                or meta.get("seed") != args.case_seed):
            raise ValueError("common cases metadata differs from frozen protocol")
        (out / "cases.pt").write_bytes(common_cases.read_bytes())
    cases_meta = dict(bundle["meta"], sha256=sha(out / "cases.pt"))
    (out / "cases.json").write_text(json.dumps(cases_meta, indent=2))
    protocol = dict(
        scope=args.scope,
        date="2026-11-09", n=50, cases=args.cases,
        case_seed=args.case_seed,
        release_seed_base=7731, dynamic_shares=dynamic_shares,
        release_time_scale=args.release_scale,
        dynamic_lead_minutes=[args.lead_min, args.lead_max],
        answer_windows=answer_windows, caps=caps, policies=policies,
        admissions=admissions,
        slack_reserve_minutes=args.slack_reserve,
        plan_pool_size=args.plan_pool_size,
        reassign_timing=args.reassign_timing,
        minimum_orders=4, turnaround_minutes=5.0, max_trips_per_engine=9,
        event_order="operational completion, release, decision, deadline, departure",
        ranking="earliest projected return, then flexible distance and node tuple",
        d2_neighborhood="Compare D1 pair insertion against relocation of at most one old unpicked pair at every active-route decision",
        d3_neighborhood=("If D2 finds no feasible active-trip insertion, move at most one accepted-unpicked order from one active trip to another and place the new order using order-preserving pair insertion; onboard orders and the currently committed next operation remain fixed"),
        d3_reassign_timing=args.reassign_timing,
        scheduling=args.scheduling,
        commitment_diagnostics=args.commitment_diagnostics,
        commitment_guard=args.commitment_guard,
        commitment_tolerance_minutes=args.commitment_tolerance,
        commitment_budget_minutes=args.commitment_budget,
        physical_config=C,
        cases_generated=common_cases is None,
        common_cases_source=(str(common_cases.relative_to(ROOT))
                             if common_cases is not None else None),
        common_cases_sha256=common_sha256,
        shared_case_archives=[str(path.relative_to(ROOT))
                              for path in shared_case_archives],
        instance_reuse_archives=[str(path.relative_to(ROOT))
                                 for path in archives],
        source_sha256=source_sha256,
        source_snapshot=source_snapshot)
    if args.traffic_cv > 0:
        protocol["stochastic_traffic"] = dict(
            distribution="mean-one lognormal multiplier",
            coefficient_of_variation=args.traffic_cv,
            common_block_correlation=args.traffic_correlation,
            block_minutes=args.traffic_block_minutes,
            replications=args.traffic_replications,
            revelation="actual current-leg ETA at leg_start",
            service_times="deterministic",
            return_legs="stochastic")
    if args.scenario_guard:
        protocol["scenario_guard"] = dict(
            scenarios=scenario_config.scenarios,
            minimum_successes=scenario_config.minimum_successes,
            maximum_active_candidates=(
                scenario_config.maximum_active_candidates),
            maximum_background_candidates=(
                scenario_config.maximum_background_candidates),
            time_limit_seconds=scenario_config.time_limit_seconds,
            risk_seed=scenario_config.risk_seed,
            execution_random_stream_separated=True,
            current_block_update="Gaussian conjugate posterior")
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2))

    _, ids = fingerprints(out / "cases.pt")
    disjoint = {str(path.relative_to(ROOT)): not bool(ids & fingerprints(path)[1])
                for path in archives}
    if not all(disjoint.values()):
        raise ValueError("dynamic pilot reused an archived instance")

    rows = []
    for instance, sample in enumerate(bundle["data"]):
        for dynamic_share in dynamic_shares:
            releases, latest, reservation = release_protocol(
                sample, instance, dynamic_share, args.release_scale,
                args.lead_min, args.lead_max)
            for cap in caps:
                for answer_window in answer_windows:
                    deadlines = {order: min(latest[order], release + answer_window)
                                 for order, release in releases.items()}
                    for traffic_replication in range(args.traffic_replications):
                        for policy in policies:
                          for admission in admissions:
                            engine = ThresholdEngine(
                                sample, C, PROFILE, 4, vehicles=9)
                            traffic_field = None
                            if args.traffic_cv > 0:
                                traffic_field = LognormalTravelField(
                                    case_seed=args.case_seed + instance,
                                    replication=traffic_replication,
                                    coefficient_of_variation=args.traffic_cv,
                                    correlation=args.traffic_correlation,
                                    block_minutes=args.traffic_block_minutes)
                            scenario_guard = None
                            if args.scenario_guard:
                                scenario_guard = ConditionalScenarioGuard(
                                    coefficient_of_variation=args.traffic_cv,
                                    correlation=args.traffic_correlation,
                                    block_minutes=args.traffic_block_minutes,
                                    case_seed=args.case_seed + instance,
                                    execution_replication=traffic_replication,
                                    config=scenario_config)
                            start = time.monotonic()
                            simulator = DynamicSimulator(
                                engine, releases, [() for _ in range(cap)],
                                policy, minimum_orders=4, turnaround=5.0,
                                answer_deadlines=deadlines,
                                admission=admission,
                                slack_reserve=args.slack_reserve,
                                plan_pool_size=args.plan_pool_size,
                                reassign_timing=args.reassign_timing,
                                scheduling=args.scheduling,
                                commitment_diagnostics=(
                                    args.commitment_diagnostics),
                                commitment_guard=args.commitment_guard,
                                commitment_tolerance=(
                                    args.commitment_tolerance),
                                commitment_budget=args.commitment_budget,
                                traffic_field=traffic_field,
                                scenario_guard=scenario_guard)
                            log = simulator.run()
                            elapsed = time.monotonic() - start
                            audited = audit_dynamic_log(
                                engine, releases, log, cap, minimum_orders=4,
                                turnaround=5.0, answer_deadlines=deadlines,
                                allow_realized_time_violations=(
                                    args.traffic_cv > 0))
                            row = describe(
                                sample, policy, admission, args.slack_reserve,
                                args.plan_pool_size, cap, answer_window,
                                releases, deadlines, log, elapsed, audited,
                                simulator.decision_timings,
                                simulator.cross_reassign_timings,
                                sum(vehicle.intentional_wait
                                    for vehicle in simulator.vehicles.values()),
                                args.scheduling,
                                simulator.commitment_decisions,
                                simulator.commitment_trace,
                                simulator.commitment_guard,
                                simulator.commitment_tolerance,
                                simulator.commitment_guard_stats)
                            row["commitment_budget"] = simulator.commitment_budget
                            if args.traffic_cv > 0:
                                row.update(
                                    traffic_replication=traffic_replication,
                                    traffic_cv=args.traffic_cv,
                                    traffic_correlation=(
                                        args.traffic_correlation),
                                    traffic_block_minutes=(
                                        args.traffic_block_minutes),
                                    traffic_case_seed=(
                                        args.case_seed + instance),
                                    stochastic_stats=dict(
                                        simulator.stochastic_stats),
                                    realized_time_violations=dict(
                                        audited["realized_time_violations"]))
                            if args.scenario_guard:
                                row["scenario_guard_stats"] = dict(
                                    simulator.scenario_guard_stats)
                            row.update(
                                instance=instance,
                                dynamic_share=dynamic_share,
                                release_scale=args.release_scale,
                                reassign_timing=args.reassign_timing,
                                reservation_orders=reservation,
                                onboard_relocation_attempts=len(
                                    simulator.onboard_relocation_timings),
                                onboard_relocation_feasible_attempts=sum(
                                    item["feasible"] for item in
                                    simulator.onboard_relocation_timings),
                                onboard_relocation_candidates=sum(
                                    item["candidates"] for item in
                                    simulator.onboard_relocation_timings),
                                onboard_relocation_selected_attempts=sum(
                                    item.get("selected", False) for item in
                                    simulator.onboard_relocation_timings),
                                vehicle_onboard_relocation_attempts=sum(
                                    item.get("scope") == "vehicle" for item in
                                    simulator.onboard_relocation_timings),
                                onboard_relocation_accepts=sum(
                                    item["event"] == "accept"
                                    and item.get("onboard_relocation", False)
                                    for item in log),
                                max_onboard_relocation_seconds=max(
                                    (item["seconds"] for item in
                                     simulator.onboard_relocation_timings),
                                    default=0.0))
                            rows.append(row)

    with (out / "rows.jsonl").open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
    result = dict(
        status="completed", pilot=True, independently_audited=len(rows),
        no_exact_instances_reused=disjoint,
        summary=aggregate(rows, admissions, caps, dynamic_shares,
                          answer_windows, policies),
        scenario_sha256=sha(out / "cases.pt"),
        protocol_sha256=sha(out / "protocol.json"),
        rows_sha256=sha(out / "rows.jsonl"))
    (out / "summary.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
