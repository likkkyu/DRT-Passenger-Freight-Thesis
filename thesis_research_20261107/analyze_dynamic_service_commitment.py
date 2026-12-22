"""Analyze first-promised versus realized service times in diagnostic runs."""

from __future__ import annotations

import hashlib
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_insertion_metrics import reconstruct
from paired_fleet_study import C


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "dynamic_service_commitment_diagnostic_protocol_20261111.md"
OUTPUT = HERE / "dynamic_service_commitment_analysis_v1.json"
ARMS = {
    "D1": HERE / "dynamic_service_commitment_d1_v1",
    "D2-MP": HERE / "dynamic_service_commitment_d2_v1",
}
TOLERANCE = 0.006
EPS = 1e-9


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def summarize_values(values: list[float]) -> dict:
    array = np.asarray(values, dtype=float)
    return {
        "count": len(values),
        "mean": float(array.mean()) if len(array) else None,
        "p50": float(np.percentile(array, 50)) if len(array) else None,
        "p95": float(np.percentile(array, 95)) if len(array) else None,
        "maximum": float(array.max()) if len(array) else None,
    }


def analyze_row(arm: str, row: dict, sample: dict) -> tuple[dict, list[dict]]:
    trace = row["commitment_trace"]
    promises = {}
    realized = defaultdict(dict)
    first_positive_source = {}
    update_events = Counter()
    update_orders = defaultdict(set)

    for event in trace:
        kind = event["event"]
        if kind == "promise_created":
            for key, promise in event["promises"].items():
                order = int(key)
                if order in promises:
                    raise ValueError("duplicate promise")
                promises[order] = promise
        elif kind == "plan_update":
            source = event["source"]
            update_events[source] += 1
            for key, change in event["changes"].items():
                order = int(key)
                delivery_change = change["delivery_change"]
                pickup_change = change["pickup_change"]
                if ((delivery_change is not None and delivery_change > TOLERANCE)
                        or (pickup_change is not None and pickup_change > TOLERANCE)):
                    update_orders[source].add(order)
                if (delivery_change is not None
                        and delivery_change > TOLERANCE
                        and order not in first_positive_source):
                    first_positive_source[order] = source
        elif kind == "service_realized":
            order = int(event["order"])
            metric = event["metric"]
            if metric in realized[order]:
                raise ValueError("duplicate realized metric")
            realized[order][metric] = float(event["actual"])
        else:
            raise ValueError(f"unknown diagnostic event {kind}")

    accepted = {int(event["order"]) for event in row["log"]
                if event["event"] == "accept"}
    if set(promises) != accepted or set(realized) != accepted:
        raise ValueError("promises and realized orders do not match acceptances")
    if any(set(values) != {"pickup_start", "delivery_arrival"}
           for values in realized.values()):
        raise ValueError("each accepted order must realize pickup and delivery")

    plain = {key: value.tolist() if hasattr(value, "tolist") else value
             for key, value in sample.items()}
    opening = C["OPERATION_START"]
    releases = {int(key): float(value) for key, value in row["releases"].items()}
    records = []
    for order in sorted(accepted):
        promise = promises[order]
        pickup_actual = realized[order]["pickup_start"]
        delivery_actual = realized[order]["delivery_arrival"]
        pickup_promised = promise["pickup_start"]
        delivery_promised = promise["delivery_arrival"]
        if pickup_promised is None or delivery_promised is None:
            raise ValueError("first promise is incomplete")
        delivery_late = (plain["time_windows"][order - 1 + len(releases)][1]
                         - opening) * 60
        predicted_lateness = max(0.0, delivery_promised - delivery_late)
        actual_lateness = max(0.0, delivery_actual - delivery_late)
        if predicted_lateness > TOLERANCE:
            late_class = "predicted_late_at_acceptance"
        elif actual_lateness > TOLERANCE:
            late_class = "became_late_after_acceptance"
        else:
            late_class = "not_late"
        records.append({
            "arm": arm,
            "instance": int(row["instance"]),
            "order": order,
            "dynamic": releases[order] > EPS,
            "accept_time": float(promise["accept_time"]),
            "vehicle": int(promise["vehicle"]),
            "trip": int(promise["trip"]),
            "promised_pickup_start": float(pickup_promised),
            "actual_pickup_start": pickup_actual,
            "pickup_change": pickup_actual - pickup_promised,
            "positive_pickup_change": max(0.0, pickup_actual - pickup_promised),
            "promised_delivery_arrival": float(delivery_promised),
            "actual_delivery_arrival": delivery_actual,
            "delivery_change": delivery_actual - delivery_promised,
            "positive_delivery_change": max(0.0, delivery_actual - delivery_promised),
            "predicted_delivery_lateness_at_acceptance": predicted_lateness,
            "actual_delivery_lateness": actual_lateness,
            "late_class": late_class,
            "first_positive_delivery_update_source": first_positive_source.get(order),
        })

    insertion, _ = reconstruct(row)
    dynamic_records = [item for item in records if item["dynamic"]]
    row_result = {
        "arm": arm,
        "instance": int(row["instance"]),
        "completed": int(row["completed"]),
        "dynamic_completed": int(insertion["dynamic_completed"]),
        "active_trip_insertions": int(insertion["active_trip_insertions"]),
        "total_delivery_lateness": float(sum(
            item["actual_delivery_lateness"] for item in records)),
        "algorithm_seconds": float(row["algorithm_seconds"]),
        "accepted_orders": len(records),
        "dynamic_accepted_orders": len(dynamic_records),
        "dynamic_delivery_worsened_over_tolerance": sum(
            item["positive_delivery_change"] > TOLERANCE
            for item in dynamic_records),
        "dynamic_pickup_worsened_over_tolerance": sum(
            item["positive_pickup_change"] > TOLERANCE
            for item in dynamic_records),
        "plan_update_events": dict(update_events),
        "orders_touched_by_positive_update": {
            source: len(orders) for source, orders in sorted(update_orders.items())},
    }
    return row_result, records


def aggregate(arm: str, rows: list[dict], records: list[dict]) -> dict:
    dynamic = [item for item in records if item["dynamic"]]
    all_accepted = records

    def scope(items):
        pickup_positive = [item["positive_pickup_change"] for item in items
                           if item["positive_pickup_change"] > TOLERANCE]
        delivery_positive = [item["positive_delivery_change"] for item in items
                             if item["positive_delivery_change"] > TOLERANCE]
        return {
            "orders": len(items),
            "pickup_worsened_over_tolerance": sum(
                item["positive_pickup_change"] > TOLERANCE for item in items),
            "pickup_worsened_share": (sum(
                item["positive_pickup_change"] > TOLERANCE for item in items)
                / len(items) if items else None),
            "delivery_worsened_over_tolerance": sum(
                item["positive_delivery_change"] > TOLERANCE for item in items),
            "delivery_worsened_share": (sum(
                item["positive_delivery_change"] > TOLERANCE for item in items)
                / len(items) if items else None),
            "positive_pickup_change_minutes": summarize_values(pickup_positive),
            "positive_delivery_change_minutes": summarize_values(delivery_positive),
            "late_classes": dict(Counter(item["late_class"] for item in items)),
            "first_positive_delivery_update_sources": dict(Counter(
                item["first_positive_delivery_update_source"] or "none"
                for item in items)),
        }

    event_counts = Counter()
    touched = Counter()
    for row in rows:
        event_counts.update(row["plan_update_events"])
        touched.update(row["orders_touched_by_positive_update"])
    return {
        "arm": arm,
        "instances": len(rows),
        "means": {
            metric: float(statistics.mean(row[metric] for row in rows))
            for metric in ("completed", "dynamic_completed",
                           "active_trip_insertions", "total_delivery_lateness",
                           "algorithm_seconds")
        },
        "dynamic_accepted": scope(dynamic),
        "all_accepted": scope(all_accepted),
        "plan_update_events": dict(event_counts),
        "row_summed_orders_touched_by_positive_update": dict(touched),
    }


def main() -> None:
    source_artifacts = {}
    row_results = []
    records = []
    reference_cases = None
    reference_exogenous = None
    for arm, folder in ARMS.items():
        summary = json.loads((folder / "summary.json").read_text())
        protocol = json.loads((folder / "protocol.json").read_text())
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise ValueError(f"archive hash mismatch for {arm}/{filename}")
        if not protocol.get("commitment_diagnostics"):
            raise ValueError("diagnostics were not enabled")
        case_hash = sha256(folder / "cases.pt")
        if reference_cases is None:
            reference_cases = case_hash
        elif case_hash != reference_cases:
            raise ValueError("arms do not share byte-identical cases")
        samples = torch.load(folder / "cases.pt", map_location="cpu",
                             weights_only=True)["data"]
        rows = load_rows(folder)
        if len(rows) != 8:
            raise ValueError("each arm must contain eight rows")
        exogenous = [(row["releases"], row["answer_deadlines"],
                      row["reservation_orders"]) for row in rows]
        if reference_exogenous is None:
            reference_exogenous = exogenous
        elif exogenous != reference_exogenous:
            raise ValueError("paired exogenous inputs differ")
        source_artifacts[arm] = {
            "directory": folder.name,
            "cases_sha256": case_hash,
            "protocol_sha256": sha256(folder / "protocol.json"),
            "rows_sha256": sha256(folder / "rows.jsonl"),
        }
        for row in rows:
            result, order_records = analyze_row(
                arm, row, samples[int(row["instance"])])
            row_results.append(result)
            records.extend(order_records)

    by_arm = {
        arm: aggregate(
            arm, [row for row in row_results if row["arm"] == arm],
            [record for record in records if record["arm"] == arm])
        for arm in ARMS
    }
    paired_context = {}
    for metric in ("completed", "dynamic_completed", "active_trip_insertions",
                   "total_delivery_lateness", "algorithm_seconds"):
        left = sorted([row for row in row_results if row["arm"] == "D2-MP"],
                      key=lambda item: item["instance"])
        right = sorted([row for row in row_results if row["arm"] == "D1"],
                       key=lambda item: item["instance"])
        differences = [a[metric] - b[metric] for a, b in zip(left, right)]
        paired_context[metric] = {
            "mean_difference": float(statistics.mean(differences)),
            "positive_zero_negative": [
                sum(value > EPS for value in differences),
                sum(abs(value) <= EPS for value in differences),
                sum(value < -EPS for value in differences),
            ],
            "instance_differences": differences,
        }

    d2_dynamic = by_arm["D2-MP"]["dynamic_accepted"]
    share_trigger = d2_dynamic["delivery_worsened_share"] > 0.05
    p95 = d2_dynamic["positive_delivery_change_minutes"]["p95"]
    p95_trigger = p95 is not None and p95 > 2.0
    assertions = {
        "all_16_rows_included": len(row_results) == 16,
        "common_cases_byte_identical": True,
        "paired_exogenous_inputs_identical": True,
        "all_archive_hashes_match": True,
        "promises_match_acceptances": True,
        "every_acceptance_has_pickup_and_delivery_realization": True,
    }
    result = {
        "version": "dynamic-service-commitment-analysis-v1",
        "analysis_scope": "eight-case descriptive mechanism diagnostic",
        "protocol_sha256": sha256(PROTOCOL),
        "tolerance_minutes": TOLERANCE,
        "source_artifacts": source_artifacts,
        "assertions": assertions,
        "rows": len(row_results),
        "row_metrics": row_results,
        "order_records": records,
        "arm_summaries": by_arm,
        "paired_context": paired_context,
        "pre_registered_mechanism_gate": {
            "dynamic_delivery_worsened_share_threshold": 0.05,
            "positive_delivery_change_p95_minutes_threshold": 2.0,
            "observed_dynamic_delivery_worsened_share": d2_dynamic[
                "delivery_worsened_share"],
            "observed_positive_delivery_change_p95_minutes": p95,
            "share_triggered": share_trigger,
            "p95_triggered": p95_trigger,
            "proceed_to_commitment_guard_development": (
                share_trigger or p95_trigger),
        },
    }
    if not all(assertions.values()):
        raise RuntimeError(f"assertion failure: {assertions}")
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "passed": True, "rows": len(row_results),
        "mechanism_gate": result["pre_registered_mechanism_gate"],
        "output": str(OUTPUT), "sha256": sha256(OUTPUT),
    }, indent=2))


if __name__ == "__main__":
    main()
