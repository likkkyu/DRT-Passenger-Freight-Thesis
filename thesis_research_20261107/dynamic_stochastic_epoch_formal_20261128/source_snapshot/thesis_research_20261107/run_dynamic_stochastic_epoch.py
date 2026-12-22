"""Paired high-stress comparison of D1-SP and D2-SP under a 50 ms epoch budget."""

import argparse
import inspect
import platform
from pathlib import Path
import random
import shutil

import torch

from dynamic_pilot import release_protocol
from paired_fleet_study import C, PROFILE, scenarios
from run_dynamic_budget_threshold import HERE, ROOT, LEAD, ANSWER, save, sha, run_case
from stochastic_travel import LognormalTravelField
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints


ARMS = ("D1-SP", "D2-SP")
BUDGET = 0.050
ARCHIVES = (
    "dynamic_epoch_pilot_20261127",
    "dynamic_equal_epoch_budget_20261127",
    "dynamic_factorial_confirmation_d0_earliest_v2",
    "dynamic_d2_component_ablation_d1_sp_v1",
    "dynamic_stochastic_confirmation_d1_h_v1",
    "dynamic_commitment_budget_external_b00_v1",
)


def snapshot(output):
    files = [
        "dynamic_stochastic_epoch_protocol_20261128.md", Path(__file__).name,
        "run_dynamic_budget_threshold.py", "analyze_dynamic_service_recheck.py",
        "analyze_dynamic_stochastic_epoch.py",
        "dynamic_epoch_budget.py", "dynamic_events.py", "dynamic_suffix.py",
        "audit_dynamic_events.py", "verify_dynamic_trip_ledger.py",
        "dynamic_pilot.py", "threshold_model.py", "paired_fleet_study.py",
        "stochastic_travel.py", "stochastic_scenario_guard.py",
        "verify_paired_fleet.py",
    ]
    paths = [*(HERE / name for name in files), Path(scenarios.__file__),
             Path(inspect.getfile(scenarios.MCVRPPDTWDataset)),
             Path(inspect.getfile(ThresholdEngine.__mro__[1]))]
    hashes = {}
    for source in paths:
        relative = source.resolve().relative_to(ROOT)
        target = output / "source_snapshot" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        hashes[str(relative)] = sha(target)
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pilot", "formal"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--pilot-cases", type=Path)
    args = parser.parse_args()
    pilot = args.mode == "pilot"
    if not pilot and args.pilot_cases is None:
        parser.error("formal mode requires the independent --pilot-cases bundle")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    output = args.output
    output.mkdir(exist_ok=False, parents=True)
    seed, n, reps = (28112801, 4, 3) if pilot else (28112832, 16, 30)
    case_file = output / "cases.pt"
    scenarios.save(scenarios.make(n=50, samples=n, seed=seed), case_file)
    samples, signatures = fingerprints(case_file)
    archives = [HERE / name / "cases.pt" for name in ARCHIVES]
    if not pilot:
        archives.append(args.pilot_cases)
    for archive in archives:
        if signatures & fingerprints(archive)[1]:
            raise ValueError(f"Scenario overlap with {archive}")
    protocol = dict(mode=args.mode, cases=n, case_seed=seed, replications=reps,
                    case_bundle_sha256=sha(case_file), budget_seconds=BUDGET,
                    bootstrap_seed=28112891, bootstrap_draws=10_000,
                    comparison=ARMS, primary="dynamic deliveries by closing",
                    closing_minutes=60 * (C["OPERATION_END"] - C["OPERATION_START"]),
                    travel_cv=0.20, travel_correlation=0.50, travel_block_minutes=30,
                    cap=5, minimum_orders=4, config=C, profile=PROFILE,
                    system=platform.platform(), python=platform.python_version(),
                    torch=str(torch.__version__), sources_sha256=snapshot(output))
    save(output / "protocol.json", protocol)
    hashes = {}
    for index, sample in enumerate(samples):
        releases, latest, _ = release_protocol(sample, seed + index, 0.5, 1., *LEAD)
        deadlines = {order: min(latest[order], release + ANSWER)
                     for order, release in releases.items()}
        rows = []
        for rep in range(reps):
            arms = list(ARMS)
            random.Random(28112864 + index * reps + rep).shuffle(arms)
            for arm in arms:
                engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
                field = LognormalTravelField(
                    seed + index, rep, coefficient_of_variation=0.20,
                    correlation=0.50, block_minutes=30.)
                result = run_case(sample, engine, 5, 4, releases, deadlines, arm,
                                  BUDGET, traffic_field=field)
                rows.append(dict(result, replication=rep))
        path = output / f"scenario_{index:03d}.json"
        save(path, dict(index=index, releases=releases, deadlines=deadlines, rows=rows))
        hashes[path.name] = sha(path)
        print(f"{args.mode} scenario {index + 1}/{n}", flush=True)
    save(output / "status.json", dict(status="complete", cases=n,
                                      trajectories=n * reps * len(ARMS), artifacts=hashes))


if __name__ == "__main__":
    main()
