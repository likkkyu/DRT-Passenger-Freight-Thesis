"""Regression gate for the bounded D2-O onboard-delivery fallback.

The fixture is the independently verified local exact-coverage run.  It
contains three unique structural states that were feasible under complete
small-suffix enumeration but missed by D2.  This check does not estimate
performance; it only verifies that the new neighborhood has the intended
scope and recovers those known witnesses.
"""

import hashlib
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
OUTPUT = HERE / "dynamic_onboard_relocation_cases_v1.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def structural_signature(row):
    state = row["state"]
    fields = {key: state[key] for key in (
        "node", "ready_time", "trip_departure", "passenger_load",
        "cargo_load", "onboard", "completed", "required",
        "primary_flexible", "alternatives")}
    return json.dumps(
        [row["instance"], row["new_order"], row["vehicle"], fields],
        sort_keys=True, separators=(",", ":"))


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


def one_onboard_delivery_relocated(original, candidate, new_order, n,
                                   onboard_deliveries):
    """Return the relocated node if candidate differs by one-node movement."""
    without_new = tuple(node for node in candidate
                        if node not in {new_order, new_order + n})
    if len(without_new) != len(original) or without_new == original:
        return None
    for node in onboard_deliveries:
        if node not in original or node not in without_new:
            continue
        old_reduced = list(original)
        new_reduced = list(without_new)
        old_reduced.remove(node)
        new_reduced.remove(node)
        if old_reduced == new_reduced:
            return node
    return None


def main():
    rows = [json.loads(line) for line in
            (FIXTURE / "local_rows.jsonl").read_text().splitlines()]
    unique = {}
    for row in rows:
        unique[structural_signature(row)] = row
    misses = [row for row in unique.values()
              if row["exact"]["feasible"] and not row["d2"]["feasible"]]
    if len(misses) != 3:
        raise AssertionError(f"expected three unique D2 misses, got {len(misses)}")

    bundle = torch.load(FIXTURE / "cases.pt", map_location="cpu",
                        weights_only=False)
    engines = {
        instance: ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        for instance, sample in enumerate(bundle["data"])}
    cases = []
    for row in sorted(misses, key=structural_signature):
        engine = engines[row["instance"]]
        state = restore_state(row)
        plans = [tuple(row["state"]["primary_flexible"])] + [
            tuple(plan) for plan in row["state"]["alternatives"]]
        d2 = {}
        d2o = {}
        origins = {}
        for flexible in plans:
            plan = SuffixPlan(None, None, flexible)
            for item in relocate_one_pair_options(
                    engine, state, plan, row["new_order"], 4):
                d2[item[2]] = item
            for item in relocate_one_onboard_delivery_options(
                    engine, state, plan, row["new_order"], 4):
                d2o[item[2]] = item
                origins.setdefault(item[2], []).append(flexible)
        if d2:
            raise AssertionError("saved D2 miss is no longer a D2 miss")
        if not d2o:
            raise AssertionError("D2-O failed to recover an exact witness")

        exact = resequence_options_small(
            engine, state, SuffixPlan(None, None, plans[0]),
            row["new_order"], minimum_orders=4, max_nodes=8)
        exact_map = {item[2]: item for item in exact}
        if not set(d2o) <= set(exact_map):
            raise AssertionError("D2-O returned a suffix outside exact enumeration")
        exact_best = tuple(row["exact"]["best_suffix"])
        if exact_best not in d2o:
            raise AssertionError("D2-O did not recover the saved exact-best suffix")

        onboard_deliveries = {
            item.order + engine.n for item in state.onboard}
        moved_nodes = {}
        for suffix in d2o:
            witnesses = {
                one_onboard_delivery_relocated(
                    original, suffix, row["new_order"], engine.n,
                    onboard_deliveries)
                for original in origins[suffix]}
            witnesses.discard(None)
            if not witnesses:
                raise AssertionError(
                    "candidate is not insertion plus one onboard delivery move")
            moved_nodes[str(list(suffix))] = sorted(witnesses)
        if not set(node - engine.n for nodes in moved_nodes.values()
                   for node in nodes) <= {item.order for item in state.onboard}:
            raise AssertionError("moved a delivery that was not onboard")

        cases.append(dict(
            instance=row["instance"], snapshot=row["snapshot"],
            new_order=row["new_order"], vehicle=row["vehicle"],
            onboard_orders=[item.order for item in state.onboard],
            d2_options=0, d2o_options=len(d2o),
            exact_options=len(exact),
            d2o_subset_of_exact=True,
            exact_best_recovered=True,
            best_suffix=list(exact_best),
            moved_delivery_nodes=sorted({
                node for nodes in moved_nodes.values() for node in nodes})))

    result = dict(
        status="passed", fixture=str(FIXTURE),
        fixture_cases_sha256=sha(FIXTURE / "cases.pt"),
        fixture_rows_sha256=sha(FIXTURE / "local_rows.jsonl"),
        unique_exact_misses=len(misses), recovered=len(cases),
        all_candidates_exact_feasible=True,
        only_onboard_deliveries_relocated=True,
        original_vehicle_preserved=True, cases=cases)
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(OUTPUT).name).write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
