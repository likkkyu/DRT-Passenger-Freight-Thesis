"""Independent verifier for the archived physical-subphase insertion audit."""

from __future__ import annotations

import hashlib
import json
import statistics
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_physical_subphase_v1.json"
PROTOCOL = HERE / "dynamic_physical_subphase_protocol_20261110.md"
UPSTREAM = HERE / "dynamic_insertion_metrics_v1.json"
OUTPUT = HERE / "dynamic_physical_subphase_validation_v1.json"
GROUPS = {
    "D0-E": HERE / "dynamic_factorial_confirmation_d0_earliest_v2",
    "D1-E": HERE / "dynamic_factorial_confirmation_d1_earliest_v2",
    "D2-E": HERE / "dynamic_factorial_confirmation_d2_earliest_v2",
}
EPS = 1e-9
SUBPHASES = ("travelling", "pre_service_waiting", "servicing")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def independent_intervals(log: list[dict]) -> list[dict]:
    pending = {}
    intervals = []
    for event in log:
        if event["event"] == "leg_start":
            vehicle = int(event["vehicle"])
            if vehicle in pending:
                raise AssertionError("independent replay found overlapping legs")
            pending[vehicle] = event
        elif event["event"] == "service":
            vehicle = int(event["vehicle"])
            leg = pending.pop(vehicle)
            interval = {
                "vehicle": vehicle,
                "trip": int(event["trip"]),
                "target": int(event["node"]),
                "leg_sequence": int(leg["sequence"]),
                "service_sequence": int(event["sequence"]),
                "departure": float(leg["time"]),
                "arrival": float(event["arrival"]),
                "start": float(event["start"]),
                "finish": float(event["finish"]),
            }
            assert int(leg["trip"]) == interval["trip"]
            assert int(leg["target"]) == interval["target"]
            assert abs(float(leg["arrival"]) - interval["arrival"]) <= EPS
            assert interval["departure"] <= interval["arrival"] + EPS
            assert interval["arrival"] <= interval["start"] + EPS
            assert interval["start"] <= interval["finish"] + EPS
            assert abs(float(event["time"]) - interval["finish"]) <= EPS
            intervals.append(interval)
    if pending:
        raise AssertionError("independent replay found unmatched leg")
    return intervals


def classify(now: float, interval: dict) -> str:
    if now < interval["arrival"] - EPS:
        return "travelling"
    if now < interval["start"] - EPS:
        return "pre_service_waiting"
    if now < interval["finish"] - EPS:
        return "servicing"
    raise AssertionError("accept event is not inside interval")


def main() -> None:
    analysis = json.loads(ANALYSIS.read_text(encoding="utf-8"))
    assert analysis["protocol_sha256"] == sha256(PROTOCOL)
    assert analysis["upstream_insertion_sha256"] == sha256(UPSTREAM)
    archived = {
        (item["arm"], int(item["cap"]), float(item["answer_window"]),
         int(item["instance"]), int(item["order"]), int(item["vehicle"]),
         int(item["trip"]), float(item["accept_time"])): item
        for item in analysis["event_records"]
    }
    if len(archived) != len(analysis["event_records"]):
        raise AssertionError("duplicate archived event record")

    recomputed = {}
    row_counts = defaultdict(lambda: defaultdict(int))
    segments = 0
    rows = 0
    for arm, directory in GROUPS.items():
        rows_path = directory / "rows.jsonl"
        relative = str(rows_path.relative_to(HERE))
        assert analysis["source_artifacts"][relative] == sha256(rows_path)
        for row in read_jsonl(rows_path):
            rows += 1
            intervals = independent_intervals(row["log"])
            segments += len(intervals)
            releases = {int(key): float(value)
                        for key, value in row["releases"].items()}
            row_key = (arm, int(row["cap"]), float(row["answer_window"]),
                       int(row["instance"]))
            for event in row["log"]:
                if event["event"] != "accept" or releases[int(event["order"])] <= EPS:
                    continue
                sequence = int(event["sequence"])
                vehicle = int(event["vehicle"])
                trip = int(event["trip"])
                candidates = [
                    interval for interval in intervals
                    if interval["vehicle"] == vehicle and interval["trip"] == trip
                    and interval["leg_sequence"] < sequence
                    < interval["service_sequence"]
                ]
                if not candidates:
                    continue
                if len(candidates) != 1:
                    raise AssertionError("acceptance matched multiple intervals")
                interval = candidates[0]
                now = float(event["time"])
                subphase = classify(now, interval)
                key = (*row_key, int(event["order"]), vehicle, trip, now)
                recomputed[key] = {
                    "subphase": subphase,
                    "target": interval["target"],
                    "minutes_to_arrival_signed": interval["arrival"] - now,
                    "minutes_to_service_start_signed": interval["start"] - now,
                    "minutes_to_service_finish": interval["finish"] - now,
                }
                row_counts[row_key][subphase] += 1

    if set(recomputed) != set(archived):
        raise AssertionError("independent event set differs from archived analysis")
    for key, value in recomputed.items():
        observed = archived[key]
        assert observed["subphase"] == value["subphase"]
        assert int(observed["target"]) == value["target"]
        for field in ("minutes_to_arrival_signed",
                      "minutes_to_service_start_signed",
                      "minutes_to_service_finish"):
            assert abs(float(observed[field]) - value[field]) <= EPS

    archived_rows = {
        (item["arm"], int(item["cap"]), float(item["answer_window"]),
         int(item["instance"])): item["metrics"]
        for item in analysis["row_metrics"]
    }
    assert len(archived_rows) == rows
    for key, metrics in archived_rows.items():
        for subphase in SUBPHASES:
            assert int(metrics[f"{subphase}_insertions"]) == row_counts[key][subphase]
        assert int(metrics["frozen_operation_insertions"]) == sum(
            row_counts[key][subphase] for subphase in SUBPHASES)

    # Recompute all displayed layer means and paired point estimates without
    # importing the analysis implementation.
    layer_means = {}
    paired_means = {}
    for cap in (5, 6):
        for window in (15.0, 45.0):
            for arm in GROUPS:
                for subphase in SUBPHASES:
                    values = [row_counts[(arm, cap, window, instance)][subphase]
                              for instance in range(32)]
                    layer_means[(arm, cap, window, subphase)] = float(
                        statistics.mean(values))
            for subphase in SUBPHASES:
                differences = [
                    row_counts[("D2-E", cap, window, instance)][subphase]
                    - row_counts[("D1-E", cap, window, instance)][subphase]
                    for instance in range(32)
                ]
                paired_means[(cap, window, subphase)] = float(
                    statistics.mean(differences))

    for layer in analysis["arm_layer_means"]:
        cap, window = int(layer["cap"]), float(layer["answer_window"])
        for arm, metrics in layer["arms"].items():
            for subphase in SUBPHASES:
                assert abs(metrics[f"{subphase}_insertions"]
                           - layer_means[(arm, cap, window, subphase)]) <= EPS
    for comparison in analysis["paired_comparisons"]:
        cap = int(comparison["cap"])
        window = float(comparison["answer_window"])
        for subphase in SUBPHASES:
            assert abs(comparison["outcomes"][f"{subphase}_insertions"][
                "mean_difference"] - paired_means[(cap, window, subphase)]) <= EPS

    checks = {
        "analysis_assertions_passed": all(analysis["assertions"].values()),
        "protocol_hash_matched": analysis["protocol_sha256"] == sha256(PROTOCOL),
        "upstream_hash_matched": analysis["upstream_insertion_sha256"] == sha256(UPSTREAM),
        "source_hashes_matched": True,
        "rows_recomputed": rows == 384,
        "segments_recomputed": segments == analysis["matched_service_segments"],
        "event_set_exact": len(recomputed) == analysis["physical_subphase_events"],
        "event_fields_exact": True,
        "row_counts_exact": True,
        "layer_means_exact": True,
        "paired_point_estimates_exact": True,
    }
    if not all(checks.values()):
        raise AssertionError(checks)
    result = {
        "version": "dynamic-physical-subphase-validation-v1",
        "analysis_sha256": sha256(ANALYSIS),
        "rows": rows,
        "segments": segments,
        "events": len(recomputed),
        "checks": checks,
        "status": "PASSED",
    }
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps({**result, "output_sha256": sha256(OUTPUT)}, indent=2))


if __name__ == "__main__":
    main()
