"""Dynamic policies on frozen Shenzhen road matrices, using the same release protocol."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import sys
import time

import torch
from dynamic_pilot import release_protocol, describe
from dynamic_events import DynamicSimulator
from audit_dynamic_events import audit_dynamic_log

ROOT = Path(__file__).resolve().parents[1]
ROAD = ROOT/"experiments/shenzhen_real_road_20261112"
sys.path.insert(0, str(ROAD))
sys.path.insert(0, str(ROOT/"experiments/audit_v2_20261126"))
from road_route_engine import RoadRouteEngine
from validated_audit import validate_sample


class RoadThresholdEngine(RoadRouteEngine):
    minimum_orders = 4


class TimedDecisionSimulator(DynamicSimulator):
    """Measure the enclosing epoch without changing simulated event times."""

    def __init__(self, *args, **kwargs):
        self.epoch_seconds = []
        super().__init__(*args, **kwargs)

    def _decision_epoch(self, now):
        started = time.perf_counter()
        try:
            return super()._decision_epoch(now)
        finally:
            self.epoch_seconds.append(time.perf_counter() - started)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args):
    torch.set_num_threads(1)
    source = args.cases/"cases.pt"
    manifest = json.loads((args.cases/"manifest.json").read_text())
    assert manifest["case_sha256"] == sha(source)
    data = torch.load(source, map_location="cpu", weights_only=True)["data"]
    plan = json.loads((ROAD/"formal_p1_v1/plan.json").read_text())
    config, profile = plan["physical_config"], plan["normalization_profile"]
    indices = list(range(len(data)))
    development = []
    cap, answer_window, turnaround = 5, 45., 5.
    policies = (("D0", "locked", 1), ("D1-SP", "insertion", 1), ("D2-MP", "resequence", 4))
    if args.compare_single_plan:
        if manifest["pilot"] or len(data) != 32:
            raise ValueError("The component comparison requires all 32 formal scenarios")
        policies = (policies[1], ("D2-SP", "resequence", 1), policies[2])
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = dict(pilot=manifest["pilot"], scope="aggregate-calibrated fixed-speed real-road semi-synthetic dynamic transfer",
                    input_sha256=sha(source), indices=indices, excluded_development=development, cap=cap, dynamic_share=.5,
                    answer_window=answer_window, release_lead_minutes=[60, 150], turnaround=turnaround,
                    admission="hold_50", policies=policies,
                    comparison="post-hoc transfer ablation" if args.compare_single_plan else "original policy comparison",
                    timing_scope="whole _decision_epoch; excludes simulator event ingestion, dispatch I/O and audit"
                    if args.compare_single_plan else "per-order _decide",
                    source_sha256={
                        str(p.relative_to(ROOT)): sha(p) for p in (
                            Path(__file__).resolve(), Path(__file__).with_name("dynamic_pilot.py"),
                            Path(__file__).with_name("dynamic_events.py"), Path(__file__).with_name("dynamic_suffix.py"),
                            Path(__file__).with_name("audit_dynamic_events.py"), ROAD/"road_route_engine.py",
                            ROOT/"experiments/audit_v2_20261126/validated_audit.py")})
    (args.output/"protocol.json").write_text(json.dumps(protocol, indent=2))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("road dynamic timeout")))
    signal.alarm(args.timeout)
    count = 0
    try:
        for index in indices:
            sample = data[index]
            validate_sample(sample, road=True)
            distance = sample["road_distance_matrix_km"]
            travel = sample["road_travel_time_matrix_hours"]
            # Existing dynamic certificate and independent event replay use
            # fixed speed times. Refuse any road case outside that domain.
            error_hours = float((distance/config["VEHICLE_SPEED"]-travel).abs().max())
            assert error_hours < 1e-6
            releases, latest, _ = release_protocol(sample, 2026112613+index, .5, 1., 60., 150.)
            deadlines = {order: min(latest[order], release+answer_window)
                         for order, release in releases.items()}
            row = dict(instance=index, travel_matrix_max_error_hours=error_hours, methods={})
            for name, policy, pool in policies:
                engine = RoadThresholdEngine(sample, config, profile, vehicles=9)
                started = time.monotonic()
                simulator = TimedDecisionSimulator if args.compare_single_plan else DynamicSimulator
                sim = simulator(engine, releases, [() for _ in range(cap)], policy,
                                       minimum_orders=4, turnaround=turnaround, answer_deadlines=deadlines,
                                       admission="hold_50", plan_pool_size=pool, scheduling="earliest")
                log = sim.run()
                elapsed = time.monotonic()-started
                checked = audit_dynamic_log(engine, releases, log, cap, minimum_orders=4,
                                            turnaround=turnaround, answer_deadlines=deadlines)
                result = describe(sample, policy, "hold_50", None, pool, cap,
                                  answer_window, releases, deadlines, log, elapsed, checked,
                                  sim.decision_timings, sim.cross_reassign_timings,
                                  sum(v.intentional_wait for v in sim.vehicles.values()), "earliest")
                result["dynamic_completed"] = sum(releases[order] > 0 for order in checked["delivered"])
                if args.compare_single_plan:
                    result["decision_epoch_seconds"] = sim.epoch_seconds
                row["methods"][name] = result
            (args.output/f"instance_{index:03d}.json").write_text(json.dumps(row, indent=2, allow_nan=False))
            count += 1
            print(f"road dynamic {count}/{len(indices)}", flush=True)
    except BaseException as exc:
        (args.output/"status.json").write_text(json.dumps(dict(status="failed", cases=count, error=repr(exc))))
        raise
    else:
        (args.output/"status.json").write_text(json.dumps(dict(status="completed", cases=count)))
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--compare-single-plan", action="store_true",
                        help="Run D1-SP, D2-SP and D2-MP with enclosing epoch timing")
    args = parser.parse_args()
    assert args.timeout > 0
    run(args)
