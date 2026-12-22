"""Run paired epoch-budget or trip-threshold experiments on frozen N50 scenarios."""

import argparse
import hashlib
import inspect
import itertools
import json
import platform
from pathlib import Path
import random
import time

from audit_dynamic_events import audit_dynamic_log
from dynamic_epoch_budget import BudgetedDynamicSimulator
from dynamic_events import DynamicSimulator
from verify_dynamic_trip_ledger import verify_trip_ledger


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GPS_FILE = ROOT / "experiments/real_demand_calibration_20261126/formal_cases/cases.pt"
LEAD = (60., 150.)
ANSWER = 45.
TURNAROUND = 5.
ROUND_LIMITS = (.05, .20)
ARMS = {
    "D0": ("locked", 1),
    "D1-SP": ("insertion", 1),
    "D2-SP": ("resequence", 1),
    "D2-MP": ("resequence", 4),
    "D2-LR": ("resequence", 1),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


def run_case(sample, engine, cap, minimum, releases, deadlines, label, budget,
             traffic_field=None):
    policy, pool = ARMS[label]
    simulator = DynamicSimulator if budget is None else BudgetedDynamicSimulator
    timing = ({} if budget is None else
              dict(epoch_seconds=budget, local_reoptimization=(label == "D2-LR")))
    start = time.perf_counter()
    sim = simulator(
        engine, releases, [()] * cap, policy, minimum_orders=minimum,
        turnaround=TURNAROUND, answer_deadlines=deadlines, admission="hold_50",
        plan_pool_size=pool, scheduling="earliest", traffic_field=traffic_field,
        **timing)
    log = sim.run()
    elapsed = time.perf_counter() - start
    audit = audit_dynamic_log(engine, releases, log, cap, minimum_orders=minimum,
                              turnaround=TURNAROUND, answer_deadlines=deadlines,
                              allow_realized_time_violations=sim.stochastic_execution)
    trips, completed = verify_trip_ledger(log, len(releases), minimum=minimum)
    if completed != len(audit["delivered"]):
        raise ValueError("independent audits disagree on deliveries")
    pickup = {e["node"]: e["finish"] for e in log
              if e["event"] == "service" and e["node"] <= engine.n}
    deliveries = {str(e["node"] - engine.n): e["arrival"]
                  for e in log if e["event"] == "service" and e["node"] > engine.n}
    if len(pickup) != completed or len(deliveries) != completed:
        raise ValueError("inconsistent service count")
    departed = set()
    dynamic_insertions = 0
    for event in log:
        if event["event"] == "trip_start":
            departed.add((event["vehicle"], event["trip"]))
        elif (event["event"] == "accept" and releases[event["order"]] > 0
              and (event["vehicle"], event["trip"]) in departed):
            dynamic_insertions += 1
    empty_distance = 0.
    onboard = {vehicle: set() for vehicle in range(cap)}
    departure_times = {}
    batch_wait = []
    for event in log:
        kind = event["event"]
        if kind not in {"accept", "trip_start", "service", "leg_start", "return_leg_start"}:
            continue
        vehicle = event["vehicle"]
        trip = (vehicle, event["trip"])
        if kind == "accept" and trip not in departure_times:
            batch_wait.append(event["time"] - releases[event["order"]])
        elif kind == "trip_start":
            departure_times[trip] = event["time"]
        elif kind == "leg_start" and not onboard[vehicle]:
            empty_distance += engine.distance[event["source"]][event["target"]]
        elif kind == "return_leg_start":
            empty_distance += engine.distance[event["source"]][0]
        elif kind == "service":
            node = event["node"]
            if node <= engine.n:
                onboard[vehicle].add(node)
            else:
                onboard[vehicle].remove(node - engine.n)
    response = [e["time"] - releases[e["order"]] for e in log
                if e["event"] in {"accept", "reject"} and releases[e["order"]] > 0]
    return dict(
        label=label, cap=cap, minimum=minimum, budget_seconds=budget,
        completed=completed,
        dynamic_completed=sum(releases[i] > 0 for i in audit["delivered"]),
        active_insertions=dynamic_insertions, trips=trips, empty_km=empty_distance,
        dynamic_answer_min=sum(response)/len(response) if response else None,
        depot_accept_wait_min=sum(batch_wait)/len(batch_wait) if batch_wait else None,
        delivery_arrivals=deliveries, simulator_seconds=elapsed,
        epochs=getattr(sim, "epoch_timings", []), log=log)


def archive_sources(out, scenarios, threshold_engine, validate_sample, fingerprints, road):
    names = ("run_dynamic_budget_threshold.py", "dynamic_epoch_budget.py",
             "dynamic_events.py", "dynamic_suffix.py", "audit_dynamic_events.py",
             "verify_dynamic_trip_ledger.py", "dynamic_pilot.py",
             "threshold_model.py", "run_shenzhen_calibrated_dynamic.py",
             "paired_fleet_study.py", "stochastic_travel.py",
             "stochastic_scenario_guard.py", "run_fleet_screen.py",
             "analyze_dynamic_budget_threshold.py")
    files = [*(HERE / name for name in names), Path(scenarios.__file__),
             Path(inspect.getfile(scenarios.MCVRPPDTWDataset)),
             Path(inspect.getfile(threshold_engine.__mro__[1])),
             Path(inspect.getfile(validate_sample)), Path(inspect.getfile(fingerprints)),
             road / "road_route_engine.py", road / "formal_p1_v1/plan.json"]
    records = {}
    for path in files:
        path = path.resolve()
        relative = str(path.relative_to(ROOT))
        saved = out / "source_snapshot" / relative
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(path.read_bytes())
        records[relative] = sha(saved)
    return records


def main():
    import torch
    import dynamic_pilot
    from paired_fleet_study import C, PROFILE, scenarios
    from run_shenzhen_calibrated_dynamic import RoadThresholdEngine, ROAD, validate_sample
    from threshold_model import ThresholdEngine
    from verify_paired_fleet import fingerprints

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pilot", "budget", "threshold"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    output = args.output
    output.mkdir(exist_ok=False, parents=True)
    seed = 27112701 if args.mode == "pilot" else 27112732
    n = 4 if args.mode == "pilot" else 32
    sample_file = output / "cases.pt"
    if args.mode == "threshold":
        sample_file.write_bytes((output.parent / "dynamic_equal_epoch_budget_20261127/cases.pt").read_bytes())
    else:
        scenarios.save(scenarios.make(n=50, samples=n, seed=seed), sample_file)
    synthetic, signatures = fingerprints(sample_file)
    existing_archives = {
        "main": HERE / "dynamic_factorial_confirmation_d0_earliest_v2/cases.pt",
        "component": HERE / "dynamic_d2_component_ablation_d1_sp_v1/cases.pt",
        "traffic": HERE / "dynamic_stochastic_confirmation_d1_h_v1/cases.pt",
        "budget": HERE / "dynamic_commitment_budget_external_b00_v1/cases.pt",
    }
    if args.mode != "pilot":
        existing_archives["pilot"] = output.parent / "dynamic_epoch_pilot_20261127/cases.pt"
    for key, archive in existing_archives.items():
        if signatures & fingerprints(archive)[1]:
            raise ValueError(f"reused {key} scenario")
    datasets = {"synthetic": synthetic}
    if args.mode == "budget":
        gps_manifest = json.loads(GPS_FILE.with_name("manifest.json").read_text())
        if gps_manifest["pilot"] or sha(GPS_FILE) != gps_manifest["case_sha256"]:
            raise ValueError("GPS case bundle does not match frozen manifest")
        gps = torch.load(GPS_FILE, map_location="cpu", weights_only=True)["data"]
        if len(gps) != 32:
            raise ValueError("unexpected number of GPS scenarios")
        datasets["shenzhen_gps"] = gps
    if args.mode == "threshold":
        grid = list(itertools.product(
            (3, 5), (2, 4, 6), ("D0", "D1-SP", "D2-SP"), (None,)))
        primary = "D2-SP minus D1-SP within threshold and fleet; difference from m=4"
    else:
        grid = list(itertools.product(
            (5,), (4,), ("D1-SP", "D2-SP", "D2-MP", "D2-LR"), ROUND_LIMITS))
        primary = "D2-SP minus D1-SP on synthetic dynamic completions at 50 ms"
    save(output / "protocol.json", dict(
        mode=args.mode, primary=primary, n_by_dataset={k:len(v) for k,v in datasets.items()},
        case_seed=seed, seed_order=27112764, bootstrap_seed=27112791, bootstrap_draws=10000,
        paired_case_sha256=sha(sample_file), gps_case_sha256=sha(GPS_FILE) if "shenzhen_gps" in datasets else None,
        overlap_with_named_archives=0, lead_minutes=LEAD, dynamic_share=.5,
        answer_minutes=ANSWER, turnaround_minutes=TURNAROUND, reservation="by order type",
        scheduling="earliest", admission="hold_50",
        circuit="depot construction, active insertions, optional pool refresh",
        truncate="completed certificates are eligible; unfinished candidates discarded; previously accepted obligations continue",
        wall_clock="single-process serial; excludes I/O, event ingestion, operational dispatch and audit",
        threshold_grid=grid, cpu=platform.machine(), system=platform.platform(),
        python=platform.python_version(), torch=str(torch.__version__),
        config=C, profile=PROFILE, sources_sha256=archive_sources(
            output, scenarios, ThresholdEngine, validate_sample, fingerprints, ROAD)))
    road_settings = json.loads((ROAD / "formal_p1_v1/plan.json").read_text())
    progress = 0
    for dataset, samples in datasets.items():
        for index, sample in enumerate(samples):
            gps = dataset == "shenzhen_gps"
            if gps:
                validate_sample(sample, road=True)
            release_key = (2026112613 + index if gps else seed + index)
            releases, latest, reserved = dynamic_pilot.release_protocol(
                sample, release_key, .5, 1., *LEAD)
            deadlines = {i: min(latest[i], release + ANSWER) for i, release in releases.items()}
            run_order = list(grid)
            random.Random(27112764 + index).shuffle(run_order)
            results = []
            for cap, minimum, label, budget in run_order:
                if gps:
                    engine = RoadThresholdEngine(sample, road_settings["physical_config"],
                                                 road_settings["normalization_profile"], vehicles=9)
                else:
                    engine = ThresholdEngine(sample, C, PROFILE, minimum, vehicles=9)
                results.append(run_case(sample, engine, cap, minimum,
                                        releases, deadlines, label, budget))
            save(output / f"{dataset}_{index:03d}.json", dict(
                dataset=dataset, instance=index, releases=releases, deadlines=deadlines,
                reservation=reserved, results=results))
            progress += 1
            print(f"{dataset} {index + 1}/{len(samples)}", flush=True)
    save(output / "status.json", dict(status="complete", scenarios=progress, trajectories=progress * len(grid)))


if __name__ == "__main__":
    main()
