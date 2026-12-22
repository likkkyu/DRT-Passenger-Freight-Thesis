"""Deterministic two-vehicle witness for D2-OV's activation semantics."""

import json
from pathlib import Path

import torch

from dynamic_suffix import (OnboardOrder, SuffixPlan, VehicleState,
                            relocate_one_onboard_delivery_options,
                            relocate_one_pair_options,
                            resequence_options_small)
from paired_fleet_study import C, PROFILE
from threshold_model import ThresholdEngine


HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "dynamic_local_exact_coverage_v1"
OUTPUT = HERE / "dynamic_vehicle_onboard_resequence_cases_v1.json"


def restore_state(row):
    saved = row["state"]
    return VehicleState(
        vehicle_id=row["vehicle"], node=saved["node"],
        ready_time=saved["ready_time"],
        trip_departure=saved["trip_departure"],
        passenger_load=saved["passenger_load"],
        cargo_load=saved["cargo_load"],
        onboard=tuple(OnboardOrder(item["order"], item["pickup_finish"])
                      for item in saved["onboard"]),
        completed=tuple(saved["completed"]),
        required=tuple(saved["required"]))


def options(generator, engine, state, row):
    found = {}
    plans = [tuple(row["state"]["primary_flexible"])] + [
        tuple(plan) for plan in row["state"]["alternatives"]]
    for flexible in plans:
        for item in generator(
                engine, state, SuffixPlan(None, None, flexible),
                row["new_order"], 4):
            found[item[2]] = item
    return found


def main():
    rows = [json.loads(line) for line in
            (FIXTURE / "local_rows.jsonl").read_text().splitlines()]
    selected = {row["snapshot"]: row for row in rows
                if row["instance"] == 3 and row["new_order"] == 50
                and row["snapshot"] in {152, 153}}
    if set(selected) != {152, 153}:
        raise AssertionError("missing frozen two-vehicle witness rows")
    bundle = torch.load(FIXTURE / "cases.pt", map_location="cpu",
                        weights_only=False)
    engine = ThresholdEngine(bundle["data"][3], C, PROFILE, 4, vehicles=9)

    regular_row = selected[152]
    fallback_row = selected[153]
    regular_state = restore_state(regular_row)
    fallback_state = restore_state(fallback_row)
    regular_d2 = options(
        relocate_one_pair_options, engine, regular_state, regular_row)
    fallback_d2 = options(
        relocate_one_pair_options, engine, fallback_state, fallback_row)
    fallback_d2o = options(
        relocate_one_onboard_delivery_options, engine, fallback_state,
        fallback_row)
    if not regular_d2 or fallback_d2 or not fallback_d2o:
        raise AssertionError("fixture no longer has the required activation shape")

    exact = resequence_options_small(
        engine, fallback_state,
        SuffixPlan(None, None,
                   tuple(fallback_row["state"]["primary_flexible"])),
        fallback_row["new_order"], minimum_orders=4, max_nodes=8)
    exact_suffixes = {item[2] for item in exact}
    if not set(fallback_d2o) <= exact_suffixes:
        raise AssertionError("fallback vehicle generated a non-exact suffix")

    old_global_fallback_runs = not bool(regular_d2 or fallback_d2)
    vehicle_level_union = [
        *[(regular_row["vehicle"], suffix, "D2")
          for suffix in regular_d2],
        *[(fallback_row["vehicle"], suffix, "D2-O")
          for suffix in fallback_d2o]]
    if old_global_fallback_runs or not any(
            vehicle == 4 and source == "D2-O"
            for vehicle, _, source in vehicle_level_union):
        raise AssertionError("D2-OV did not retain the vehicle-level fallback")

    result = dict(
        status="passed", instance=3, new_order=50,
        regular_vehicle=regular_row["vehicle"],
        regular_vehicle_d2_options=len(regular_d2),
        fallback_vehicle=fallback_row["vehicle"],
        fallback_vehicle_d2_options=len(fallback_d2),
        fallback_vehicle_d2o_options=len(fallback_d2o),
        old_global_fallback_would_run=old_global_fallback_runs,
        d2ov_retains_regular_and_fallback_candidates=True,
        fallback_candidates_subset_of_exact=True,
        global_candidate_count=len(vehicle_level_union))
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(OUTPUT).name).write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
