"""Measure D1/D2 local-feasibility coverage against exact suffix enumeration.

This is a mechanism diagnostic on states reached by one frozen D2-MP online
trajectory.  It is not an end-to-end optimality oracle.  The protocol is in
``dynamic_exact_benchmark_protocol_20261110.md``.
"""

import argparse
import hashlib
import json
import math
import signal
import statistics
import time
from pathlib import Path

import torch

from audit_dynamic_events import audit_dynamic_log
from dynamic_events import DynamicSimulator
from dynamic_pilot import release_protocol
from dynamic_suffix import (InfeasibleSuffix, SuffixPlan, insertion_options,
                            relocate_one_pair_options, replay_suffix,
                            resequence_options_small)
from paired_fleet_study import C, PROFILE, ROOT, scenarios
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "dynamic_exact_benchmark_protocol_20261110.md"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(values):
    if not values:
        return None
    ordered = sorted(float(value) for value in values)
    return dict(
        n=len(ordered), min=min(ordered),
        median=statistics.median(ordered),
        mean=statistics.mean(ordered), max=max(ordered))


def onboard_json(state):
    return [dict(order=item.order, pickup_finish=item.pickup_finish)
            for item in state.onboard]


class ExactCoverageSimulator(DynamicSimulator):
    """D2 simulator that observes, but does not alter, eligible decisions."""

    def __init__(self, *args, instance, max_nodes, **kwargs):
        self.instance = instance
        self.max_exact_nodes = max_nodes
        self.local_rows = []
        self.decision_attempts_observed = 0
        self.active_vehicle_projections = 0
        self.skipped_node_limit = 0
        self.skipped_invalid_baseline = 0
        self.skipped_no_active_vehicle = 0
        super().__init__(*args, **kwargs)

    def _observe_vehicle(self, now, order, vehicle):
        state = self._current_state(vehicle, now)
        if state is None or vehicle.trip_id is None:
            return
        self.active_vehicle_projections += 1
        plans = list(dict.fromkeys(
            [tuple(vehicle.remaining), *vehicle.alternatives]))
        if not plans:
            self.skipped_invalid_baseline += 1
            return
        primary = plans[0]
        if len(primary) + 2 > self.max_exact_nodes:
            self.skipped_node_limit += 1
            return
        primary_plan = SuffixPlan(None, None, primary)
        try:
            replay_suffix(self.engine, state, primary_plan, self.minimum_orders)
        except InfeasibleSuffix:
            self.skipped_invalid_baseline += 1
            return
        primary_nodes = sorted(primary)
        if any(sorted(plan) != primary_nodes for plan in plans):
            raise RuntimeError("plan-pool alternatives changed the represented nodes")

        d1 = {}
        d2 = {}
        valid_plans = 0
        for flexible in plans:
            plan = SuffixPlan(None, None, flexible)
            try:
                replay_suffix(self.engine, state, plan, self.minimum_orders)
            except InfeasibleSuffix:
                continue
            valid_plans += 1
            for item in insertion_options(
                    self.engine, state, plan, order, self.minimum_orders):
                d1[item[2]] = item
            for item in relocate_one_pair_options(
                    self.engine, state, plan, order, self.minimum_orders):
                d2[item[2]] = item

        started = time.perf_counter()
        exact = resequence_options_small(
            self.engine, state, primary_plan, order,
            minimum_orders=self.minimum_orders,
            max_nodes=self.max_exact_nodes)
        exact_seconds = time.perf_counter() - started
        exact_by_suffix = {item[2]: item for item in exact}
        d1_missing = sorted(set(d1) - set(exact_by_suffix))
        d2_missing = sorted(set(d2) - set(exact_by_suffix))
        if d1_missing or d2_missing:
            raise RuntimeError(
                f"bounded neighborhood escaped exact space: "
                f"D1={len(d1_missing)}, D2={len(d2_missing)}")
        for suffix, item in {**d1, **d2}.items():
            exact_item = exact_by_suffix[suffix]
            if (abs(item[3].returned - exact_item[3].returned) > 1e-9
                    or abs(item[3].flexible_distance
                           - exact_item[3].flexible_distance) > 1e-9):
                raise RuntimeError("same exact suffix produced a different certificate")

        onboard = {item.order for item in state.onboard}
        accepted_unpicked = (set(state.required) - set(state.completed) - onboard)
        total_nodes = len(primary) + 2
        row = dict(
            snapshot=len(self.local_rows), instance=self.instance,
            time=float(now), new_order=order,
            release=self.requests[order].release,
            answer_deadline=self.answer_deadlines[order],
            at_deadline=bool(now >= self.answer_deadlines[order] - 1e-7),
            vehicle=vehicle.vehicle_id, trip=vehicle.trip_id,
            projected_from_committed=(vehicle.phase == "committed"),
            original_phase=vehicle.phase,
            state=dict(
                node=state.node, ready_time=state.ready_time,
                trip_departure=state.trip_departure,
                passenger_load=state.passenger_load,
                cargo_load=state.cargo_load,
                onboard=onboard_json(state),
                completed=list(state.completed), required=list(state.required),
                primary_flexible=list(primary),
                alternatives=[list(plan) for plan in plans[1:]]),
            structure=dict(
                total_exact_nodes=total_nodes,
                existing_flexible_nodes=len(primary),
                completed_orders=len(state.completed),
                onboard_orders=len(onboard),
                accepted_unpicked_orders=len(accepted_unpicked),
                retained_plans=len(plans), valid_retained_plans=valid_plans),
            enumeration=dict(
                raw_permutations=math.factorial(total_nodes),
                exact_seconds=exact_seconds,
                exact_feasible_options=len(exact)),
            d1=dict(
                feasible=bool(d1), unique_options=len(d1),
                best_returned=(min(item[3].returned for item in d1.values())
                               if d1 else None)),
            d2=dict(
                feasible=bool(d2), unique_options=len(d2),
                best_returned=(min(item[3].returned for item in d2.values())
                               if d2 else None)),
            exact=dict(
                feasible=bool(exact),
                best_returned=(exact[0][3].returned if exact else None),
                best_suffix=(list(exact[0][2]) if exact else None)),
            subset_checks=dict(d1_in_exact=True, d2_in_exact=True))
        if exact:
            row["d1"]["return_regret_minutes"] = (
                row["d1"]["best_returned"] - row["exact"]["best_returned"]
                if d1 else None)
            row["d2"]["return_regret_minutes"] = (
                row["d2"]["best_returned"] - row["exact"]["best_returned"]
                if d2 else None)
        self.local_rows.append(row)

    def _decide(self, now, order):
        self.decision_attempts_observed += 1
        before = len(self.local_rows)
        for vehicle in self.vehicles.values():
            self._observe_vehicle(now, order, vehicle)
        if len(self.local_rows) == before and not any(
                vehicle.trip_id is not None
                and self._current_state(vehicle, now) is not None
                for vehicle in self.vehicles.values()):
            self.skipped_no_active_vehicle += 1
        return super()._decide(now, order)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", type=int, default=8)
    parser.add_argument("--case-seed", type=int, default=41826017)
    parser.add_argument("--max-exact-nodes", type=int, default=8)
    parser.add_argument("--timeout-seconds", type=int, default=1800)
    args = parser.parse_args()
    if args.cases != 8 or args.case_seed != 41826017:
        raise ValueError("frozen protocol requires 8 cases and seed 41826017")
    if args.max_exact_nodes != 8 or args.timeout_seconds != 1800:
        raise ValueError("frozen protocol requires 8 exact nodes and 1800 seconds")
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir(parents=True)

    def timeout_handler(*_):
        raise TimeoutError("local exact coverage exceeded the 30-minute hard timeout")

    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(args.timeout_seconds)

    archives = sorted({path.resolve() for path in HERE.rglob("cases.pt")})
    archives.extend(path.resolve() for path in (
        ROOT / "experiments/hard4_confirmation_20261106/confirmation_v1/common_n50_seed9416377.pt",
        ROOT / "experiments/neural_confirmation_20261107/confirmation_v1/common_n50_seed20711369.pt")
                    if path.is_file())
    archives = sorted(set(archives))
    sources = [Path(__file__), PROTOCOL, HERE / "dynamic_events.py",
               HERE / "dynamic_suffix.py", HERE / "dynamic_exact_oracle.py",
               HERE / "audit_dynamic_events.py", HERE / "dynamic_pilot.py",
               HERE / "threshold_model.py", Path(scenarios.__file__)]
    source_sha256 = {str(path.relative_to(ROOT)): sha(path) for path in sources}
    for path in sources:
        target = args.output / "source_snapshot" / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())

    bundle = scenarios.make(n=50, samples=args.cases, seed=args.case_seed)
    scenarios.save(bundle, args.output / "cases.pt")
    _, ids = fingerprints(args.output / "cases.pt")
    disjoint = {str(path.relative_to(ROOT)): not bool(ids & fingerprints(path)[1])
                for path in archives}
    if not all(disjoint.values()):
        raise ValueError("local exact diagnostic reused an archived instance")

    protocol = dict(
        scope="Local exact suffix-coverage mechanism diagnostic; not full-horizon optimality.",
        date="2026-11-10", cases=8, n=50, case_seed=41826017,
        cap=5, dynamic_share=0.5, dynamic_lead_minutes=[60.0, 150.0],
        answer_window=45.0, admission="hold_50", policy="resequence",
        plan_pool_size=4, scheduling="earliest", minimum_orders=4,
        turnaround_minutes=5.0, max_exact_nodes=8,
        timeout_seconds=1800,
        unit="vehicle-new-order-decision-time projection",
        inference="descriptive; repeated projections cluster within instance",
        source_sha256=source_sha256,
        protocol_markdown_sha256=sha(PROTOCOL),
        archive_instance_disjoint=disjoint)
    (args.output / "protocol.json").write_text(json.dumps(protocol, indent=2))

    local_rows = []
    trajectories = []
    counters = dict(
        decision_attempts_observed=0, active_vehicle_projections=0,
        skipped_node_limit=0, skipped_invalid_baseline=0,
        skipped_no_active_vehicle=0)
    started_all = time.perf_counter()
    for instance, sample in enumerate(bundle["data"]):
        releases, latest, reservation = release_protocol(
            sample, instance, 0.5, lead_min=60.0, lead_max=150.0)
        deadlines = {order: min(latest[order], release + 45.0)
                     for order, release in releases.items()}
        engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        simulator = ExactCoverageSimulator(
            engine, releases, [() for _ in range(5)], "resequence",
            minimum_orders=4, turnaround=5.0,
            answer_deadlines=deadlines, admission="hold_50",
            plan_pool_size=4, scheduling="earliest",
            instance=instance, max_nodes=args.max_exact_nodes)
        log = simulator.run()
        audit = audit_dynamic_log(
            engine, releases, log, 5, minimum_orders=4, turnaround=5.0,
            answer_deadlines=deadlines)
        if not audit["passed"]:
            raise RuntimeError(f"trajectory audit failed for instance {instance}")
        for key in counters:
            counters[key] += getattr(simulator, key)
        local_rows.extend(simulator.local_rows)
        trajectories.append(dict(
            instance=instance, releases={str(k): v for k, v in releases.items()},
            answer_deadlines={str(k): v for k, v in deadlines.items()},
            reservation_orders=reservation, log=log, audit=audit,
            local_projection_rows=len(simulator.local_rows)))
        with (args.output / "local_rows.jsonl").open("w") as handle:
            for row in local_rows:
                handle.write(json.dumps(row, separators=(",", ":")) + "\n")
        with (args.output / "trajectories.jsonl").open("w") as handle:
            for row in trajectories:
                handle.write(json.dumps(row, separators=(",", ":")) + "\n")
        print(json.dumps(dict(
            progress=f"{instance + 1}/{args.cases}",
            instance_local_rows=len(simulator.local_rows),
            cumulative_local_rows=len(local_rows))), flush=True)

    exact_feasible = [row for row in local_rows if row["exact"]["feasible"]]
    d1_covered = [row for row in exact_feasible if row["d1"]["feasible"]]
    d2_covered = [row for row in exact_feasible if row["d2"]["feasible"]]
    d2_incremental = [row for row in exact_feasible
                      if row["d2"]["feasible"] and not row["d1"]["feasible"]]
    d2_missed = [row for row in exact_feasible if not row["d2"]["feasible"]]
    result = dict(
        status="completed", scope=protocol["scope"],
        independently_audited_trajectories=len(trajectories),
        cases_sha256=sha(args.output / "cases.pt"),
        protocol_sha256=sha(args.output / "protocol.json"),
        local_rows_sha256=sha(args.output / "local_rows.jsonl"),
        trajectories_sha256=sha(args.output / "trajectories.jsonl"),
        elapsed_seconds=time.perf_counter() - started_all,
        counters=counters,
        eligible_local_projections=len(local_rows),
        contributing_instances=len({row["instance"] for row in local_rows}),
        projections_per_instance={str(instance): sum(
            row["instance"] == instance for row in local_rows)
                                  for instance in range(args.cases)},
        exact_feasible_projections=len(exact_feasible),
        d1_exact_feasibility_coverage=(len(d1_covered) / len(exact_feasible)
                                       if exact_feasible else None),
        d2_exact_feasibility_coverage=(len(d2_covered) / len(exact_feasible)
                                       if exact_feasible else None),
        d2_incremental_over_d1=len(d2_incremental),
        d2_missed_exact_feasible=len(d2_missed),
        subset_checks=dict(
            d1_in_exact=all(row["subset_checks"]["d1_in_exact"]
                            for row in local_rows),
            d2_in_exact=all(row["subset_checks"]["d2_in_exact"]
                            for row in local_rows)),
        exact_seconds=summarize(
            row["enumeration"]["exact_seconds"] for row in local_rows),
        raw_permutations_total=sum(
            row["enumeration"]["raw_permutations"] for row in local_rows),
        d1_return_regret_minutes=summarize(
            row["d1"].get("return_regret_minutes") for row in d1_covered),
        d2_return_regret_minutes=summarize(
            row["d2"].get("return_regret_minutes") for row in d2_covered),
        d2_missed_snapshot_ids=[dict(instance=row["instance"],
                                     snapshot=row["snapshot"])
                                for row in d2_missed],
        warning=("State-level descriptive mechanism diagnostic on D2-reached "
                 "trajectories; not independent samples and not an end-to-end "
                 "online or perfect-information optimality gap."))
    (args.output / "summary.json").write_text(json.dumps(result, indent=2))
    signal.alarm(0)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
