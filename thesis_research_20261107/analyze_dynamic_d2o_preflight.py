"""Paired gate analysis for the frozen D2-O development preflight."""

import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized_log(log):
    cleaned = []
    for event in log:
        item = dict(event)
        if item.get("onboard_relocation") is False:
            item.pop("onboard_relocation")
        cleaned.append(item)
    return cleaned


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    folder = args.directory
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines()]
    pairs = {}
    for row in rows:
        key = (row["instance"], row["cap"], row["dynamic_share"],
               row["answer_window"], row["admission"], row["scheduling"])
        pairs.setdefault(key, {})[row["policy"]] = row
    if len(rows) != 12 or len(pairs) != 6:
        raise ValueError("expected 12 rows and six paired settings")

    scalar_fields = (
        "completed", "passenger_completed", "cargo_completed", "rejected",
        "trips", "vehicles_used", "reassignments", "orders_per_trip",
        "mean_answer_minutes", "p95_answer_minutes", "decision_calls")
    details = []
    semantic_matches = []
    releases_match = []
    deadlines_match = []
    for key, methods in sorted(pairs.items()):
        if set(methods) != {"resequence", "onboard_resequence"}:
            raise ValueError(f"incomplete method pair at {key}")
        d2 = methods["resequence"]
        d2o = methods["onboard_resequence"]
        releases_match.append(d2["releases"] == d2o["releases"])
        deadlines_match.append(
            d2["answer_deadlines"] == d2o["answer_deadlines"])
        scalar_match = all(d2[field] == d2o[field]
                           for field in scalar_fields)
        log_match = normalized_log(d2["log"]) == normalized_log(d2o["log"])
        semantic_matches.append(scalar_match and log_match)
        details.append(dict(
            instance=d2["instance"], cap=d2["cap"],
            d2_completed=d2["completed"], d2o_completed=d2o["completed"],
            completed_difference=d2o["completed"] - d2["completed"],
            onboard_relocation_attempts=d2o["onboard_relocation_attempts"],
            feasible_attempts=d2o["onboard_relocation_feasible_attempts"],
            accepts=d2o["onboard_relocation_accepts"],
            max_fallback_seconds=d2o["max_onboard_relocation_seconds"],
            d2_seconds=d2["algorithm_seconds"],
            d2o_seconds=d2o["algorithm_seconds"],
            normalized_event_log_equal=log_match))

    attempts = sum(item["onboard_relocation_attempts"] for item in rows)
    feasible = sum(item["onboard_relocation_feasible_attempts"]
                   for item in rows)
    accepts = sum(item["onboard_relocation_accepts"] for item in rows)
    d2_seconds = sum(row["algorithm_seconds"] for row in rows
                     if row["policy"] == "resequence") / 6
    d2o_seconds = sum(row["algorithm_seconds"] for row in rows
                      if row["policy"] == "onboard_resequence") / 6
    result = dict(
        status="analyzed", scope="development preflight; not confirmatory",
        rows=len(rows), pairs=len(pairs),
        releases_identical=all(releases_match),
        answer_deadlines_identical=all(deadlines_match),
        d2_and_d2o_semantics_identical=all(semantic_matches),
        attempts=attempts, feasible_attempts=feasible, accepts=accepts,
        mechanism_gate_passed=feasible > 0,
        runtime_gate_passed=max(
            row["max_onboard_relocation_seconds"] for row in rows) <= 5.0
            and max(row["algorithm_seconds"] for row in rows) <= 60.0,
        max_fallback_seconds=max(
            row["max_onboard_relocation_seconds"] for row in rows),
        max_instance_seconds=max(row["algorithm_seconds"] for row in rows),
        mean_d2_seconds=d2_seconds, mean_d2o_seconds=d2o_seconds,
        mean_runtime_ratio=d2o_seconds / d2_seconds,
        external_validation_authorized=False,
        decision=("stop the global-fallback D2-O branch and redesign the "
                  "activation rule; do not seed-chase"),
        rows_sha256=sha(folder / "rows.jsonl"), details=details)
    output = folder.parent / "dynamic_d2o_preflight_analysis_v1.json"
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
