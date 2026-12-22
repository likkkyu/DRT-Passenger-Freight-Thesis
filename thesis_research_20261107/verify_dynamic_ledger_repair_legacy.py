"""Audit legacy executed logs and recheck contaminated local suffix projections."""

import argparse
import hashlib
import json
from pathlib import Path
import math

import torch

from audit_dynamic_events import audit_dynamic_log
from dynamic_events import DynamicSimulator
from dynamic_suffix import (OnboardOrder, SuffixPlan, VehicleState, insertion_options,
                            relocate_one_pair_options, resequence_options_small)
from paired_fleet_study import C, PROFILE
from run_shenzhen_calibrated_dynamic import RoadThresholdEngine, ROAD
from threshold_model import ThresholdEngine
from verify_dynamic_local_exact_coverage import (
    clean_legacy_completed, delivery_history, structural_signature)
from verify_dynamic_trip_ledger import MAIN, COMPONENT, BUDGET, TRAFFIC, rows


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GPS = ROOT / "experiments/real_demand_calibration_20261126"


def read(path):
    return json.loads(path.read_text())


def read_lines(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def load(path):
    return torch.load(path, map_location="cpu", weights_only=True)["data"]


def verify_core_and_road():
    result = {}
    for family, archives in (("main", MAIN), ("component", COMPONENT),
                             ("budget", BUDGET), ("traffic", TRAFFIC)):
        count = 0
        for directory in archives:
            samples = load(HERE / directory / "cases.pt")
            engines = [ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
                       for sample in samples]
            for _, row in rows([directory]):
                verify_physical(engines[row["instance"]], row, family == "traffic")
                count += 1
        result[family] = count
        print(f"{family}: {count} archived event audits", flush=True)

    config = read(ROAD / "formal_p1_v1/plan.json")
    road_cases = ROAD / "road_native_formal_test_v1_seed2026111401_n128.pt"
    gps_cases = GPS / "formal_cases/cases.pt"
    for family, folder, source in (
        ("road", HERE / "shenzhen_dynamic_formal_20261126", road_cases),
        ("gps", GPS / "formal_dynamic", gps_cases),
        ("gps_components", GPS / "transfer_ablation_v1", gps_cases),
    ):
        protocol = read(folder / "protocol.json")
        if hashlib.sha256(source.read_bytes()).hexdigest() != protocol["input_sha256"]:
            raise ValueError(f"{family} road case file does not match protocol")
        samples = load(source)
        count = 0
        for path in sorted(folder.glob("instance_*.json")):
            saved = read(path)
            engine = RoadThresholdEngine(samples[saved["instance"]], config["physical_config"],
                                         config["normalization_profile"], vehicles=9)
            for row in saved["methods"].values():
                verify_physical(engine, row, stochastic=False)
                count += 1
        result[family] = count
        print(f"{family}: {count} archived event audits", flush=True)
    return result


def verify_physical(engine, row, stochastic):
    releases = {int(order): value for order, value in row["releases"].items()}
    deadlines = {int(order): value for order, value in row["answer_deadlines"].items()}
    audited = audit_dynamic_log(
        engine, releases, row["log"], row["cap"], answer_deadlines=deadlines,
        allow_realized_time_violations=stochastic)
    served = audited["delivered"]
    if len(served) != row["completed"] or len(audited["rejected"]) != row["rejected"]:
        raise ValueError("archived terminal counts disagree with event replay")
    if "realized_time_violations" in row and row["realized_time_violations"] != audited["realized_time_violations"]:
        raise ValueError("archived physical violation counts disagree with replay")


def verify_local():
    directory = HERE / "dynamic_local_exact_coverage_v1"
    projections = read_lines(directory / "local_rows.jsonl")
    trajectories = read_lines(directory / "trajectories.jsonl")
    engines = [ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
               for sample in load(directory / "cases.pt")]
    delivery_index = delivery_history(trajectories, 50)
    changed = []
    for row in projections:
        saved = row["state"]
        extra = clean_legacy_completed(row, delivery_index)
        if not extra:
            continue
        state = VehicleState(
            vehicle_id=row["vehicle"], node=saved["node"],
            ready_time=saved["ready_time"], trip_departure=saved["trip_departure"],
            passenger_load=saved["passenger_load"], cargo_load=saved["cargo_load"],
            onboard=tuple(OnboardOrder(i["order"], i["pickup_finish"]) for i in saved["onboard"]),
            completed=tuple(saved["completed"]), required=tuple(saved["required"]))
        engine = engines[row["instance"]]
        plans = [SuffixPlan(None, None, tuple(suffix))
                 for suffix in [saved["primary_flexible"], *saved["alternatives"]]]
        d1, d2 = {}, {}
        for plan in plans:
            for item in insertion_options(engine, state, plan, row["new_order"]):
                d1[item[2]] = item
            for item in relocate_one_pair_options(engine, state, plan, row["new_order"]):
                d2[item[2]] = item
        exact = resequence_options_small(engine, state, plans[0], row["new_order"])
        before = (row["d1"]["unique_options"], row["d2"]["unique_options"],
                  row["enumeration"]["exact_feasible_options"])
        if before != (len(d1), len(d2), len(exact)):
            raise ValueError(f"corrected local comparison changed: {row['instance']} {row['snapshot']}")
        exact_routes = {item[2] for item in exact}
        if not d1.keys() <= exact_routes or not d2.keys() <= exact_routes:
            raise ValueError("corrected neighborhood is outside the local reference")
        for name, candidates in (("d1", d1), ("d2", d2)):
            if candidates and not math.isclose(
                    min(item[0] for item in candidates.values()),
                    row[name]["best_returned"], rel_tol=0., abs_tol=1e-9):
                raise ValueError(f"corrected {name} best return changed")
        if exact and (list(exact[0][2]) != row["exact"]["best_suffix"]
                      or not math.isclose(exact[0][0], row["exact"]["best_returned"],
                                          rel_tol=0., abs_tol=1e-9)):
            raise ValueError("local best certificate changed")
        changed.append(dict(instance=row["instance"], snapshot=row["snapshot"],
                            excluded_old_completed_orders=extra))
    unique = {structural_signature(row): row for row in projections}
    feasible = [row for row in unique.values() if row["exact"]["feasible"]]
    return dict(all_projections=len(projections), corrected_projections=changed,
                unique_feasible=len(feasible),
                d1_coverage=sum(row["d1"]["feasible"] for row in feasible),
                d2_coverage=sum(row["d2"]["feasible"] for row in feasible))


def verify_primary_reexecution():
    """Compare complete economic and physical traces on repeated-vehicle cases."""
    result = []
    for directory in MAIN[:3]:
        samples = load(HERE / directory / "cases.pt")
        # Select by archived count of repeat departures, the specific trigger
        # of the repaired state transition. This is a regression test, not a
        # new effectiveness sample.
        layer = [row for _, row in rows([directory])
                 if row["cap"] == 5 and row["answer_window"] == 45.]
        layer.sort(key=lambda row: (-(row["trips"] - row["vehicles_used"]),
                                    row["instance"]))
        for row in layer[:4]:
            engine = ThresholdEngine(samples[row["instance"]], C, PROFILE, 4, vehicles=9)
            releases = {int(order): value for order, value in row["releases"].items()}
            deadlines = {int(order): value for order, value in row["answer_deadlines"].items()}
            simulator = DynamicSimulator(
                engine, releases, [()] * row["cap"], row["policy"],
                answer_deadlines=deadlines, admission=row["admission"],
                plan_pool_size=row["plan_pool_size"], scheduling=row["scheduling"])
            replayed = simulator.run()
            if len(replayed) != len(row["log"]):
                raise ValueError(f"{directory} {row['instance']} event count changed")
            for left, right in zip(replayed, row["log"]):
                if left.keys() != right.keys():
                    raise ValueError(f"{directory} {row['instance']} event fields changed")
                for key, value in left.items():
                    same = (math.isclose(value, right[key], rel_tol=0., abs_tol=1e-7)
                            if isinstance(value, float) else value == right[key])
                    if not same:
                        raise ValueError(f"{directory} {row['instance']} changed {key}: {left} != {right}")
            result.append(dict(arm=directory, instance=row["instance"],
                               repeat_departures=row["trips"] - row["vehicles_used"],
                               matched_events=len(replayed)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--reexecute", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    result = {"local_projection_recheck": verify_local()}
    if not args.local_only:
        result["frozen_log_recheck"] = verify_core_and_road()
    if args.reexecute:
        result["primary_reexecution"] = verify_primary_reexecution()
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
