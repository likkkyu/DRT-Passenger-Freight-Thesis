"""Classify archived active-trip insertions by physical execution subphase."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "dynamic_physical_subphase_protocol_20261110.md"
INSERTION = HERE / "dynamic_insertion_metrics_v1.json"
OUTPUT = HERE / "dynamic_physical_subphase_v1.json"
GROUPS = {
    "D0-E": HERE / "dynamic_factorial_confirmation_d0_earliest_v2",
    "D1-E": HERE / "dynamic_factorial_confirmation_d1_earliest_v2",
    "D2-E": HERE / "dynamic_factorial_confirmation_d2_earliest_v2",
}
EPS = 1e-9
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261110
SUBPHASES = ("travelling", "pre_service_waiting", "servicing")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def mean_or_none(values):
    return float(statistics.mean(values)) if values else None


def build_segments(log: list[dict]) -> tuple[dict[int, dict], dict[int, int]]:
    """Match every service leg start to its later service completion record."""
    outstanding: dict[int, dict] = {}
    by_leg_sequence: dict[int, dict] = {}
    service_to_leg: dict[int, int] = {}
    last_finish: dict[int, float] = defaultdict(lambda: -math.inf)

    for event in log:
        kind = event["event"]
        if kind == "leg_start":
            vehicle = int(event["vehicle"])
            if vehicle in outstanding:
                raise ValueError("overlapping committed legs")
            outstanding[vehicle] = event
        elif kind == "service":
            vehicle = int(event["vehicle"])
            if vehicle not in outstanding:
                raise ValueError("service without a leg start")
            leg = outstanding.pop(vehicle)
            if (int(leg["trip"]) != int(event["trip"])
                    or int(leg["target"]) != int(event["node"])):
                raise ValueError("leg/service identity mismatch")
            departure = float(leg["time"])
            arrival = float(event["arrival"])
            start = float(event["start"])
            finish = float(event["finish"])
            if abs(float(leg["arrival"]) - arrival) > EPS:
                raise ValueError("leg/service arrival mismatch")
            if not (departure <= arrival + EPS
                    and arrival <= start + EPS
                    and start <= finish + EPS
                    and abs(float(event["time"]) - finish) <= EPS):
                raise ValueError("invalid committed-leg time certificate")
            if departure < last_finish[vehicle] - EPS:
                raise ValueError("overlapping physical operation intervals")
            last_finish[vehicle] = finish
            segment = {
                "vehicle": vehicle,
                "trip": int(event["trip"]),
                "target": int(event["node"]),
                "leg_sequence": int(leg["sequence"]),
                "service_sequence": int(event["sequence"]),
                "departure": departure,
                "arrival": arrival,
                "start": start,
                "finish": finish,
            }
            by_leg_sequence[segment["leg_sequence"]] = segment
            service_to_leg[segment["service_sequence"]] = segment["leg_sequence"]

    if outstanding:
        raise ValueError("unmatched leg start")
    return by_leg_sequence, service_to_leg


def classify_subphase(now: float, segment: dict) -> str:
    if now < segment["departure"] - EPS or now >= segment["finish"] - EPS:
        raise ValueError("acceptance outside committed operation interval")
    if now < segment["arrival"] - EPS:
        return "travelling"
    if now < segment["start"] - EPS:
        return "pre_service_waiting"
    return "servicing"


def analyze_row(row: dict, expected: dict) -> tuple[dict, list[dict], dict]:
    log = row["log"]
    segments, service_to_leg = build_segments(log)
    releases = {int(key): float(value) for key, value in row["releases"].items()}
    vehicles = {
        vehicle: {"phase": "depot", "trip": None, "segment": None}
        for vehicle in range(int(row["cap"]))
    }
    records: list[dict] = []
    node_ready = 0
    expected_sequence = 0
    last_time = -math.inf

    for event in log:
        if int(event["sequence"]) != expected_sequence:
            raise ValueError("event sequence gap")
        expected_sequence += 1
        now = float(event["time"])
        if now < last_time - EPS:
            raise ValueError("event time moved backward")
        last_time = now
        kind = event["event"]

        if kind == "trip_start":
            vehicle = vehicles[int(event["vehicle"])]
            if vehicle["phase"] != "depot":
                raise ValueError("trip starts away from depot")
            vehicle.update(phase="ready", trip=int(event["trip"]), segment=None)
        elif kind == "leg_start":
            vehicle = vehicles[int(event["vehicle"])]
            sequence = int(event["sequence"])
            if (vehicle["phase"] != "ready"
                    or vehicle["trip"] != int(event["trip"])
                    or sequence not in segments):
                raise ValueError("invalid leg start during replay")
            segment = segments[sequence]
            vehicle.update(phase="committed", segment=segment)
        elif kind == "accept" and releases[int(event["order"])] > EPS:
            vehicle_id = int(event["vehicle"])
            trip = int(event["trip"])
            vehicle = vehicles[vehicle_id]
            if vehicle["trip"] == trip and vehicle["phase"] == "ready":
                node_ready += 1
            elif vehicle["trip"] == trip and vehicle["phase"] == "committed":
                segment = vehicle["segment"]
                subphase = classify_subphase(now, segment)
                records.append({
                    "order": int(event["order"]),
                    "accept_time": now,
                    "vehicle": vehicle_id,
                    "trip": trip,
                    "target": segment["target"],
                    "subphase": subphase,
                    "minutes_to_arrival_signed": segment["arrival"] - now,
                    "minutes_to_service_start_signed": segment["start"] - now,
                    "minutes_to_service_finish": segment["finish"] - now,
                    "segment_departure": segment["departure"],
                    "segment_arrival": segment["arrival"],
                    "segment_start": segment["start"],
                    "segment_finish": segment["finish"],
                })
        elif kind == "service":
            vehicle_id = int(event["vehicle"])
            vehicle = vehicles[vehicle_id]
            leg_sequence = service_to_leg.get(int(event["sequence"]))
            if (vehicle["phase"] != "committed" or leg_sequence is None
                    or vehicle["segment"]["leg_sequence"] != leg_sequence):
                raise ValueError("service does not close current segment")
            vehicle.update(phase="ready", segment=None)
        elif kind == "return_leg_start":
            vehicle = vehicles[int(event["vehicle"])]
            if vehicle["phase"] != "ready":
                raise ValueError("return starts from invalid phase")
            vehicle.update(phase="returning", segment=None)
        elif kind == "return":
            vehicle = vehicles[int(event["vehicle"])]
            if vehicle["phase"] != "returning":
                raise ValueError("return event from invalid phase")
            vehicle.update(phase="turnaround", segment=None)
        elif kind == "turnaround_complete":
            vehicle = vehicles[int(event["vehicle"])]
            if vehicle["phase"] != "turnaround":
                raise ValueError("turnaround completes from invalid phase")
            vehicle.update(phase="depot", trip=None, segment=None)

    if any(vehicle["phase"] != "depot" for vehicle in vehicles.values()):
        raise ValueError("vehicle replay did not terminate at depot")
    counts = {subphase: sum(item["subphase"] == subphase for item in records)
              for subphase in SUBPHASES}
    frozen = len(records)
    if frozen != int(expected["frozen_operation_insertions"]):
        raise ValueError("physical subphase count disagrees with frozen insertions")
    if node_ready != int(expected["node_ready_insertions"]):
        raise ValueError("node-ready count disagrees with insertion analysis")
    if frozen + node_ready != int(expected["active_trip_insertions"]):
        raise ValueError("active insertion count disagrees with insertion analysis")
    if sum(counts.values()) != frozen:
        raise ValueError("subphases do not partition frozen insertions")

    travelling = [item for item in records if item["subphase"] == "travelling"]
    waiting = [item for item in records
               if item["subphase"] == "pre_service_waiting"]
    servicing = [item for item in records if item["subphase"] == "servicing"]
    metrics = {
        "frozen_operation_insertions": frozen,
        "node_ready_insertions": node_ready,
        "travelling_insertions": counts["travelling"],
        "pre_service_waiting_insertions": counts["pre_service_waiting"],
        "servicing_insertions": counts["servicing"],
        "travelling_share_of_frozen": counts["travelling"] / frozen if frozen else None,
        "pre_service_waiting_share_of_frozen": (
            counts["pre_service_waiting"] / frozen if frozen else None),
        "servicing_share_of_frozen": counts["servicing"] / frozen if frozen else None,
        "mean_travel_minutes_remaining": mean_or_none(
            [item["minutes_to_arrival_signed"] for item in travelling]),
        "mean_wait_minutes_remaining_to_service": mean_or_none(
            [item["minutes_to_service_start_signed"] for item in waiting]),
        "mean_service_minutes_remaining": mean_or_none(
            [item["minutes_to_service_finish"] for item in servicing]),
        "mean_committed_minutes_remaining_to_finish": mean_or_none(
            [item["minutes_to_service_finish"] for item in records]),
    }
    checks = {
        "segments_matched": len(segments),
        "frozen_partitioned": frozen,
        "expected_frozen": int(expected["frozen_operation_insertions"]),
        "expected_active": int(expected["active_trip_insertions"]),
    }
    return metrics, records, checks


def bootstrap_difference(values: list[float], rng: np.random.Generator) -> dict:
    array = np.asarray(values, dtype=float)
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    draws = array[indices].mean(axis=1)
    return {
        "mean_difference": float(array.mean()),
        "pointwise_95_percent_interval": [
            float(np.percentile(draws, 2.5)),
            float(np.percentile(draws, 97.5)),
        ],
        "positive_zero_negative": [
            int(np.sum(array > EPS)),
            int(np.sum(np.abs(array) <= EPS)),
            int(np.sum(array < -EPS)),
        ],
        "instances": len(values),
    }


def main() -> None:
    insertion = json.loads(INSERTION.read_text(encoding="utf-8"))
    if not all(insertion["assertions"].values()):
        raise RuntimeError("upstream insertion analysis did not pass")
    expected = {
        (item["arm"], int(item["cap"]), float(item["answer_window"]),
         int(item["instance"])): item["metrics"]
        for item in insertion["row_metrics"]
    }
    source_artifacts = {}
    row_results = []
    event_records = []
    total_segments = 0

    for arm, directory in GROUPS.items():
        rows_path = directory / "rows.jsonl"
        source_artifacts[str(rows_path.relative_to(HERE))] = sha256(rows_path)
        rows = load_jsonl(rows_path)
        if len(rows) != 128:
            raise ValueError(f"{arm} does not contain 128 rows")
        for row in rows:
            key = (arm, int(row["cap"]), float(row["answer_window"]),
                   int(row["instance"]))
            if key not in expected:
                raise ValueError("row missing from upstream insertion analysis")
            metrics, records, checks = analyze_row(row, expected[key])
            total_segments += checks["segments_matched"]
            row_results.append({
                "arm": arm,
                "cap": key[1],
                "answer_window": key[2],
                "instance": key[3],
                "metrics": metrics,
            })
            for record in records:
                event_records.append({
                    "arm": arm,
                    "cap": key[1],
                    "answer_window": key[2],
                    "instance": key[3],
                    **record,
                })

    row_results.sort(key=lambda item: (
        item["arm"], item["cap"], item["answer_window"], item["instance"]))
    event_records.sort(key=lambda item: (
        item["arm"], item["cap"], item["answer_window"], item["instance"],
        item["accept_time"], item["order"]))
    lookup = {
        (item["arm"], item["cap"], item["answer_window"], item["instance"]):
        item["metrics"] for item in row_results
    }

    layer_means = []
    for cap in (5, 6):
        for window in (15.0, 45.0):
            arms = {}
            for arm in GROUPS:
                rows = [lookup[(arm, cap, window, instance)]
                        for instance in range(32)]
                aggregate = {}
                for metric in (
                        "frozen_operation_insertions", "travelling_insertions",
                        "pre_service_waiting_insertions", "servicing_insertions"):
                    aggregate[metric] = float(statistics.mean(
                        row[metric] for row in rows))
                frozen_total = sum(row["frozen_operation_insertions"] for row in rows)
                for subphase, metric in (
                        ("travelling", "travelling_insertions"),
                        ("pre_service_waiting", "pre_service_waiting_insertions"),
                        ("servicing", "servicing_insertions")):
                    aggregate[f"{subphase}_share_of_pooled_frozen"] = (
                        sum(row[metric] for row in rows) / frozen_total
                        if frozen_total else None)
                records = [item for item in event_records
                           if item["arm"] == arm and item["cap"] == cap
                           and item["answer_window"] == window]
                aggregate["mean_committed_minutes_remaining_to_finish"] = mean_or_none(
                    [item["minutes_to_service_finish"] for item in records])
                aggregate["events"] = len(records)
                arms[arm] = aggregate
            layer_means.append({
                "cap": cap,
                "answer_window": window,
                "arms": arms,
            })

    rng = np.random.default_rng(BOOTSTRAP_SEED)
    comparisons = []
    for cap in (5, 6):
        for window in (15.0, 45.0):
            outcomes = {}
            for metric in ("travelling_insertions",
                           "pre_service_waiting_insertions",
                           "servicing_insertions"):
                differences = [
                    lookup[("D2-E", cap, window, instance)][metric]
                    - lookup[("D1-E", cap, window, instance)][metric]
                    for instance in range(32)
                ]
                outcomes[metric] = bootstrap_difference(differences, rng)
            comparisons.append({
                "comparison": "D2-E_minus_D1-E",
                "cap": cap,
                "answer_window": window,
                "outcomes": outcomes,
            })

    d0_zero = all(
        item["metrics"]["frozen_operation_insertions"] == 0
        and all(item["metrics"][f"{subphase}_insertions"] == 0
                for subphase in SUBPHASES)
        for item in row_results if item["arm"] == "D0-E"
    )
    frozen_total = sum(item["metrics"]["frozen_operation_insertions"]
                       for item in row_results)
    assertions = {
        "upstream_insertion_analysis_passed": all(insertion["assertions"].values()),
        "rows_384": len(row_results) == 384,
        "all_upstream_rows_matched": len(expected) == len(row_results),
        "event_records_match_frozen_total": len(event_records) == frozen_total,
        "d0_has_no_physical_subphase_insertions": d0_zero,
        "all_subphases_known": all(item["subphase"] in SUBPHASES
                                   for item in event_records),
    }
    if not all(assertions.values()):
        raise RuntimeError(f"assertion failure: {assertions}")

    output = {
        "version": "dynamic-physical-subphase-v1",
        "analysis_scope": "post-hoc physical subphase audit of archived formal logs",
        "protocol_sha256": sha256(PROTOCOL),
        "upstream_insertion_sha256": sha256(INSERTION),
        "source_artifacts": source_artifacts,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "rows": len(row_results),
        "matched_service_segments": total_segments,
        "physical_subphase_events": len(event_records),
        "assertions": assertions,
        "row_metrics": row_results,
        "event_records": event_records,
        "arm_layer_means": layer_means,
        "paired_comparisons": comparisons,
    }
    OUTPUT.write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "passed": True,
        "rows": len(row_results),
        "matched_service_segments": total_segments,
        "physical_subphase_events": len(event_records),
        "output": str(OUTPUT),
        "sha256": sha256(OUTPUT),
    }, indent=2))


if __name__ == "__main__":
    main()
