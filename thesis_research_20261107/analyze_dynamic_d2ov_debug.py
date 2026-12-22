"""Gate analysis for corrected D2-OV mechanism debugging."""

import argparse
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
FROZEN_BASELINE = HERE / "dynamic_d2o_preflight_v1" / "rows.jsonl"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def key(row):
    return row["instance"], row["cap"]


def normalize_log(log):
    cleaned = []
    for event in log:
        item = dict(event)
        if item.get("onboard_relocation") is False:
            item.pop("onboard_relocation")
        cleaned.append(item)
    return cleaned


def semantically_equal(left, right):
    fields = (
        "completed", "passenger_completed", "cargo_completed", "rejected",
        "trips", "vehicles_used", "reassignments", "orders_per_trip",
        "mean_answer_minutes", "p95_answer_minutes", "decision_calls")
    return (all(left[field] == right[field] for field in fields)
            and left["releases"] == right["releases"]
            and left["answer_deadlines"] == right["answer_deadlines"]
            and normalize_log(left["log"]) == normalize_log(right["log"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    rows_path = args.directory / "rows.jsonl"
    rows = read_rows(rows_path)
    frozen = read_rows(FROZEN_BASELINE)
    current_d2 = {key(row): row for row in rows
                  if row["policy"] == "resequence"}
    d2ov = {key(row): row for row in rows
            if row["policy"] == "vehicle_onboard_resequence"}
    frozen_d2 = {key(row): row for row in frozen
                 if row["policy"] == "resequence"}
    if not (len(rows) == 12 and len(current_d2) == len(d2ov)
            == len(frozen_d2) == 6
            and set(current_d2) == set(d2ov) == set(frozen_d2)):
        raise ValueError("incomplete or unpaired D2-OV debug rows")

    frozen_compatibility = {
        str(pair): semantically_equal(current_d2[pair], frozen_d2[pair])
        for pair in sorted(current_d2)}
    d2ov_matches = {
        str(pair): semantically_equal(d2ov[pair], current_d2[pair])
        for pair in sorted(current_d2)}
    method_rows = list(d2ov.values())
    attempts = sum(row["vehicle_onboard_relocation_attempts"]
                   for row in method_rows)
    feasible = sum(row["onboard_relocation_feasible_attempts"]
                   for row in method_rows)
    candidates = sum(row["onboard_relocation_candidates"]
                     for row in method_rows)
    selected = sum(row["onboard_relocation_selected_attempts"]
                   for row in method_rows)
    accepts = sum(row["onboard_relocation_accepts"] for row in method_rows)
    max_fallback = max(row["max_onboard_relocation_seconds"]
                       for row in method_rows)
    max_instance = max(row["algorithm_seconds"] for row in rows)
    result = dict(
        status="analyzed",
        scope="post-hoc mechanism debugging; no effect claim",
        corrected_run=True, rows=len(rows), pairs=len(current_d2),
        cases_sha256=sha(args.directory / "cases.pt"),
        rows_sha256=sha(rows_path),
        frozen_d2_rows_sha256=sha(FROZEN_BASELINE),
        current_d2_matches_frozen_d2=all(frozen_compatibility.values()),
        d2ov_matches_current_d2=all(d2ov_matches.values()),
        fallback_attempts=attempts, feasible_attempts=feasible,
        candidates=candidates, selected=selected, accepts=accepts,
        feasibility_gate_passed=feasible > 0,
        acceptance_gate_passed=accepts > 0,
        runtime_gate_passed=max_fallback <= 5 and max_instance <= 60,
        max_fallback_seconds=max_fallback,
        max_instance_seconds=max_instance,
        external_validation_authorized=False,
        decision=("stop D2-OV; retain the local exact misses as a bounded "
                  "neighborhood limitation and do not seed-chase"),
        frozen_d2_compatibility=frozen_compatibility,
        d2ov_pairwise_semantic_matches=d2ov_matches)
    output = HERE / "dynamic_d2ov_debug_analysis_v2_corrected.json"
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
