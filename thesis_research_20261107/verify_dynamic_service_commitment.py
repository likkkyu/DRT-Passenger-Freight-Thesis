"""Independent verifier for the service-commitment diagnostic analysis."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_service_commitment_analysis_v1.json"
OUTPUT = HERE / "dynamic_service_commitment_validation_v1.json"
ARMS = {
    "D1": HERE / "dynamic_service_commitment_d1_v1",
    "D2-MP": HERE / "dynamic_service_commitment_d2_v1",
}
TOLERANCE = 0.006
EPS = 1e-9


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(left, right, tolerance=1e-10):
    return abs(float(left) - float(right)) <= tolerance


def main() -> None:
    analysis = json.loads(ANALYSIS.read_text())
    expected_records = {
        (item["arm"], int(item["instance"]), int(item["order"])): item
        for item in analysis["order_records"]
    }
    recomputed = {}
    summaries = {}
    checked_rows = 0

    for arm, folder in ARMS.items():
        rows = [json.loads(line) for line in
                (folder / "rows.jsonl").read_text().splitlines() if line.strip()]
        if len(rows) != 8:
            raise ValueError("unexpected row count")
        dynamic_delivery_positive = []
        dynamic_orders = 0
        plan_sources = {}
        for row in rows:
            checked_rows += 1
            releases = {int(key): float(value)
                        for key, value in row["releases"].items()}
            promises = {}
            realized = {}
            for event in row["commitment_trace"]:
                if event["event"] == "promise_created":
                    for key, value in event["promises"].items():
                        order = int(key)
                        if order in promises:
                            raise ValueError("duplicate promise")
                        promises[order] = value
                elif event["event"] == "service_realized":
                    key = (int(event["order"]), event["metric"])
                    if key in realized:
                        raise ValueError("duplicate realization")
                    realized[key] = float(event["actual"])
                elif event["event"] == "plan_update":
                    source = event["source"]
                    plan_sources[source] = plan_sources.get(source, 0) + 1
                else:
                    raise ValueError("unknown trace event")

            accepted = {int(event["order"]) for event in row["log"]
                        if event["event"] == "accept"}
            if accepted != set(promises):
                raise ValueError("acceptance/promise mismatch")
            service_log = {
                ((int(event["node"]) - 1) % 50 + 1,
                 "pickup_start" if int(event["node"]) <= 50
                 else "delivery_arrival"):
                float(event["start"] if int(event["node"]) <= 50
                      else event["arrival"])
                for event in row["log"] if event["event"] == "service"
            }
            if service_log != realized:
                raise ValueError("diagnostic realization differs from business log")

            for order in sorted(accepted):
                promise = promises[order]
                pickup_actual = realized[(order, "pickup_start")]
                delivery_actual = realized[(order, "delivery_arrival")]
                pickup_change = pickup_actual - float(promise["pickup_start"])
                delivery_change = delivery_actual - float(
                    promise["delivery_arrival"])
                key = (arm, int(row["instance"]), order)
                record = expected_records[key]
                checks = (
                    close(record["pickup_change"], pickup_change),
                    close(record["delivery_change"], delivery_change),
                    close(record["positive_pickup_change"],
                          max(0.0, pickup_change)),
                    close(record["positive_delivery_change"],
                          max(0.0, delivery_change)),
                    bool(record["dynamic"]) == (releases[order] > EPS),
                )
                if not all(checks):
                    raise ValueError("order-level analysis mismatch")
                recomputed[key] = True
                if releases[order] > EPS:
                    dynamic_orders += 1
                    if delivery_change > TOLERANCE:
                        dynamic_delivery_positive.append(delivery_change)

        share = (len(dynamic_delivery_positive) / dynamic_orders
                 if dynamic_orders else None)
        p95 = (float(np.percentile(dynamic_delivery_positive, 95))
               if dynamic_delivery_positive else None)
        reported = analysis["arm_summaries"][arm]
        if (reported["dynamic_accepted"]["orders"] != dynamic_orders
                or reported["dynamic_accepted"][
                    "delivery_worsened_over_tolerance"]
                != len(dynamic_delivery_positive)
                or not close(reported["dynamic_accepted"][
                    "delivery_worsened_share"], share)
                or not close(reported["dynamic_accepted"][
                    "positive_delivery_change_minutes"]["p95"], p95)
                or reported["plan_update_events"] != plan_sources):
            raise ValueError("arm summary mismatch")
        summaries[arm] = {
            "dynamic_orders": dynamic_orders,
            "delivery_worsened": len(dynamic_delivery_positive),
            "delivery_worsened_share": share,
            "positive_delivery_change_p95": p95,
            "plan_update_events": plan_sources,
        }

    if len(recomputed) != len(expected_records):
        raise ValueError("not all order records were independently checked")
    d2 = summaries["D2-MP"]
    gate = analysis["pre_registered_mechanism_gate"]
    share_triggered = d2["delivery_worsened_share"] > 0.05
    p95_triggered = d2["positive_delivery_change_p95"] > 2.0
    if (gate["share_triggered"] != share_triggered
            or gate["p95_triggered"] != p95_triggered
            or gate["proceed_to_commitment_guard_development"]
            != (share_triggered or p95_triggered)):
        raise ValueError("mechanism gate mismatch")

    assertions = {
        "analysis_assertions_passed": all(analysis["assertions"].values()),
        "all_16_rows_checked": checked_rows == 16,
        "all_order_records_recomputed": len(recomputed) == len(expected_records),
        "service_trace_matches_business_log": True,
        "arm_summaries_recomputed": True,
        "mechanism_gate_recomputed": True,
    }
    result = {
        "version": "dynamic-service-commitment-validation-v1",
        "analysis_sha256": sha256(ANALYSIS),
        "assertions": assertions,
        "checked_rows": checked_rows,
        "checked_order_records": len(recomputed),
        "independent_summaries": summaries,
        "independent_gate": {
            "share_triggered": share_triggered,
            "p95_triggered": p95_triggered,
            "proceed": share_triggered or p95_triggered,
        },
    }
    if not all(assertions.values()):
        raise RuntimeError(f"assertion failure: {assertions}")
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "checked_rows": checked_rows,
                      "checked_order_records": len(recomputed),
                      "output": str(OUTPUT), "sha256": sha256(OUTPUT)},
                     indent=2))


if __name__ == "__main__":
    main()
