"""Independent replay of the local exact-coverage diagnostic."""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

import torch

from audit_dynamic_events import audit_dynamic_log
from dynamic_suffix import (OnboardOrder, SuffixPlan, VehicleState,
                            insertion_options, relocate_one_pair_options,
                            resequence_options_small)
from paired_fleet_study import C, PROFILE, ROOT
from threshold_model import ThresholdEngine

LEGACY_EVENT_SOURCE = "3015ea03fc87dd1fc9bad7ca55436bc5789caae52e41450ee084dddad57ff708"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(left, right, tolerance=1e-9):
    if left is None or right is None:
        return left is right
    return abs(float(left) - float(right)) <= tolerance


def delivery_history(trajectories, n):
    index = defaultdict(dict)
    for trace in trajectories:
        for event in trace["log"]:
            if event["event"] == "service" and event["node"] > n:
                index[trace["instance"], event["vehicle"]][event["node"] - n] = event
    return index


def clean_legacy_completed(row, index):
    """Repair only completions proved by a prior-trip delivery in the log."""
    state = row["state"]
    extras = set(state["completed"]) - set(state["required"])
    if extras and index is None:
        raise ValueError("completion outside the current trip commitment ledger")
    for order in extras:
        event = index[row["instance"], row["vehicle"]].get(order)
        if (event is None or event["trip"] == row["trip"]
                or event["time"] > state["trip_departure"] + 1e-7):
            raise ValueError("extra completion is not a delivery from an earlier trip")
    if extras:
        state["completed"] = sorted(set(state["completed"]) - extras)
    return len(extras)


def structural_signature(row):
    state = row["state"]
    fields = {key: state[key] for key in (
        "node", "ready_time", "trip_departure", "passenger_load",
        "cargo_load", "onboard", "completed", "required",
        "primary_flexible", "alternatives")}
    return json.dumps(
        [row["instance"], row["new_order"], row["vehicle"], fields],
        sort_keys=True, separators=(",", ":"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    folder = args.directory
    summary = json.loads((folder / "summary.json").read_text())
    protocol = json.loads((folder / "protocol.json").read_text())
    rows = [json.loads(line) for line in
            (folder / "local_rows.jsonl").read_text().splitlines()]
    trajectories = [json.loads(line) for line in
                    (folder / "trajectories.jsonl").read_text().splitlines()]
    bundle = torch.load(folder / "cases.pt", map_location="cpu",
                        weights_only=False)

    if summary["status"] != "completed" or len(trajectories) != 8:
        raise ValueError("incomplete local-exact experiment")
    hashes = dict(
        cases=sha(folder / "cases.pt"),
        protocol=sha(folder / "protocol.json"),
        local_rows=sha(folder / "local_rows.jsonl"),
        trajectories=sha(folder / "trajectories.jsonl"))
    for name, value in hashes.items():
        key = f"{name}_sha256"
        if summary[key] != value:
            raise ValueError(f"{name} hash mismatch")

    archived_sources_match = True
    workspace_sources_match = True
    for relative, expected in protocol["source_sha256"].items():
        snapshot = folder / "source_snapshot" / relative
        current = ROOT / relative
        archived_sources_match &= snapshot.is_file() and sha(snapshot) == expected
        workspace_sources_match &= current.is_file() and sha(current) == expected
    if not archived_sources_match:
        raise ValueError("archived source snapshot mismatch")

    engines = {
        instance: ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        for instance, sample in enumerate(bundle["data"])}
    trajectory_audits = []
    for trajectory in trajectories:
        instance = trajectory["instance"]
        releases = {int(key): value for key, value
                    in trajectory["releases"].items()}
        deadlines = {int(key): value for key, value
                     in trajectory["answer_deadlines"].items()}
        audit = audit_dynamic_log(
            engines[instance], releases, trajectory["log"], 5,
            minimum_orders=4, turnaround=5.0,
            answer_deadlines=deadlines)
        if not audit["passed"] or audit != trajectory["audit"]:
            raise ValueError(f"trajectory audit mismatch at instance {instance}")
        expected_rows = sum(row["instance"] == instance for row in rows)
        if trajectory["local_projection_rows"] != expected_rows:
            raise ValueError(f"projection count mismatch at instance {instance}")
        trajectory_audits.append(True)

    keys = {(row["instance"], row["snapshot"]) for row in rows}
    if len(keys) != len(rows):
        raise ValueError("duplicate local projection keys")
    raw_permutations = 0
    legacy = protocol["source_sha256"].get(
        "thesis_research_20261107/dynamic_events.py") == LEGACY_EVENT_SOURCE
    history = delivery_history(trajectories, protocol["n"]) if legacy else None
    normalized_projections = 0
    for index, row in enumerate(rows, 1):
        normalized_projections += bool(clean_legacy_completed(row, history))
        saved = row["state"]
        state = VehicleState(
            vehicle_id=row["vehicle"], node=saved["node"],
            ready_time=saved["ready_time"],
            trip_departure=saved["trip_departure"],
            passenger_load=saved["passenger_load"],
            cargo_load=saved["cargo_load"],
            onboard=tuple(OnboardOrder(item["order"], item["pickup_finish"])
                          for item in saved["onboard"]),
            completed=tuple(saved["completed"]),
            required=tuple(saved["required"]))
        plans = [tuple(saved["primary_flexible"])] + [
            tuple(plan) for plan in saved["alternatives"]]
        d1, d2 = {}, {}
        engine = engines[row["instance"]]
        for plan_index, flexible in enumerate(plans):
            plan = SuffixPlan(None, None, flexible)
            for item in insertion_options(
                    engine, state, plan, row["new_order"], 4):
                d1[item[2]] = item
            for item in relocate_one_pair_options(
                    engine, state, plan, row["new_order"], 4):
                d2[item[2]] = item
            if plan_index == 0:
                row["primary_only"] = dict(d1=bool(d1), d2=bool(d2))
                if d2 and not d1:
                    row["primary_only"]["witness"] = list(min(d2.values(), key=lambda item: item[:3])[2])
        exact = resequence_options_small(
            engine, state, SuffixPlan(None, None, plans[0]),
            row["new_order"], minimum_orders=4, max_nodes=8)
        exact_map = {item[2]: item for item in exact}
        if not set(d1) <= set(exact_map) or not set(d2) <= set(exact_map):
            raise ValueError(f"subset violation at local row {index - 1}")
        if (len(d1) != row["d1"]["unique_options"]
                or len(d2) != row["d2"]["unique_options"]
                or len(exact) != row["enumeration"]["exact_feasible_options"]):
            raise ValueError(f"option-count mismatch at local row {index - 1}")
        d1_best = min((item[3].returned for item in d1.values()), default=None)
        d2_best = min((item[3].returned for item in d2.values()), default=None)
        exact_best = exact[0][3].returned if exact else None
        if (not close(d1_best, row["d1"]["best_returned"])
                or not close(d2_best, row["d2"]["best_returned"])
                or not close(exact_best, row["exact"]["best_returned"])):
            raise ValueError(f"best-return mismatch at local row {index - 1}")
        if exact and list(exact[0][2]) != row["exact"]["best_suffix"]:
            raise ValueError(f"best-suffix mismatch at local row {index - 1}")
        raw_permutations += math.factorial(len(plans[0]) + 2)
        if index % 1000 == 0:
            print(json.dumps(dict(verified=index, total=len(rows))), flush=True)

    exact_feasible = [row for row in rows if row["exact"]["feasible"]]
    d1_count = sum(row["d1"]["feasible"] for row in exact_feasible)
    d2_count = sum(row["d2"]["feasible"] for row in exact_feasible)
    if (len(rows) != summary["eligible_local_projections"]
            or len(exact_feasible) != summary["exact_feasible_projections"]
            or d1_count / len(exact_feasible)
            != summary["d1_exact_feasibility_coverage"]
            or d2_count / len(exact_feasible)
            != summary["d2_exact_feasibility_coverage"]
            or raw_permutations != summary["raw_permutations_total"]):
        raise ValueError("aggregate mismatch")

    unique_rows = list({structural_signature(row): row for row in rows}.values())
    unique_exact = [row for row in unique_rows if row["exact"]["feasible"]]
    unique_d1 = sum(row["d1"]["feasible"] for row in unique_exact)
    unique_d2 = sum(row["d2"]["feasible"] for row in unique_exact)
    jointly_feasible = [row for row in exact_feasible if row["d1"]["feasible"]]
    if not all(row["d2"]["feasible"] for row in jointly_feasible):
        raise ValueError("D1 feasibility is not nested in D2")
    if not all(row["d2"]["best_returned"]
               <= row["d1"]["best_returned"] + 1e-9
               for row in jointly_feasible):
        raise ValueError("D2 best return is worse than nested D1")

    result = dict(
        status="verified", hashes_verified=True,
        archived_sources_verified=True,
        current_workspace_matches_run_sources=workspace_sources_match,
        primary_only=dict(
            denominator=len(unique_exact),
            d1=sum(row["primary_only"]["d1"] for row in unique_exact),
            d2=sum(row["primary_only"]["d2"] for row in unique_exact),
            witnesses=[dict(instance=row["instance"], snapshot=row["snapshot"],
                            new_order=row["new_order"], time=row["time"],
                            vehicle=row["vehicle"], state=row["state"],
                            suffix=row["primary_only"]["witness"])
                       for row in unique_exact if "witness" in row["primary_only"]]),
        trajectories_reaudited=len(trajectory_audits),
        local_projections_exactly_replayed=len(rows),
        prior_trip_ledger_projections_normalized=normalized_projections,
        raw_projection_results=dict(
            total=len(rows), exact_feasible=len(exact_feasible),
            d1_covered=d1_count, d2_covered=d2_count,
            d1_coverage=d1_count / len(exact_feasible),
            d2_coverage=d2_count / len(exact_feasible)),
        exact_structural_state_sensitivity=dict(
            unique_projections=len(unique_rows),
            unique_exact_feasible=len(unique_exact),
            d1_covered=unique_d1, d2_covered=unique_d2,
            d1_coverage=unique_d1 / len(unique_exact),
            d2_coverage=unique_d2 / len(unique_exact),
            d2_incremental=sum(
                row["d2"]["feasible"] and not row["d1"]["feasible"]
                for row in unique_exact),
            d2_missed=sum(not row["d2"]["feasible"]
                          for row in unique_exact)),
        nesting_verified=dict(
            d1_subset_exact=True, d2_subset_exact=True,
            d1_feasible_implies_d2_feasible=True,
            d2_best_return_no_worse_than_d1=True))
    output = args.output or (folder / "verification.json")
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
