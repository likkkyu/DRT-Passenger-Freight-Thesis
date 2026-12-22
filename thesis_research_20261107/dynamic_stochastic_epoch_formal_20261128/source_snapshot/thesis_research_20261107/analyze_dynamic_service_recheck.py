"""Recompute the order-level and closing-time supplements from archived logs."""

from collections import Counter
import json
from pathlib import Path

import numpy as np

from audit_dynamic_events import EPS, TIME_TOL
from verify_dynamic_stochastic_confirmation import GROUPS, bootstrap, load


HERE = Path(__file__).resolve().parent
CLOSING = 360.0
MAX_TRIP = 180.0


def delivered(row):
    """Order ID to (delivery arrival, onboard minutes, delivery finish)."""
    nodes = len(row["releases"])
    picked, completed = {}, {}
    for event in row["log"]:
        if event["event"] != "service":
            continue
        node = event["node"]
        if node <= nodes:
            picked[node] = event["finish"]
        else:
            order = node - nodes
            completed[order] = (
                event["arrival"], event["start"] - picked[order], event["finish"])
    return completed


def order_level():
    def primary_rows(arm):
        with (HERE / f"dynamic_factorial_confirmation_{arm}_v2"
              / "rows.jsonl").open() as source:
            rows = map(json.loads, source)
            return {row["instance"]: row for row in rows
                    if row["cap"] == 5 and row["answer_window"] == 45}

    d1, d2 = map(primary_rows, ("d1_earliest", "d2_earliest"))
    if d1.keys() != d2.keys() or len(d1) != 32:
        raise ValueError("Expected 32 paired primary scenes")
    counts = Counter()
    shifts = []
    for case in sorted(d1):
        left, right = d1[case], d2[case]
        if any(left[field] != right[field] for field in ("releases", "answer_deadlines")):
            raise ValueError(f"Different exogenous input for scene {case}")
        a, b = map(delivered, (left, right))
        added, displaced, common = b.keys() - a.keys(), a.keys() - b.keys(), a.keys() & b.keys()
        releases = left["releases"]
        if any(releases[str(order)] <= EPS for order in added | displaced):
            raise ValueError(f"Unexpected reservation-order change in scene {case}")
        counts.update(added=len(added), displaced=len(displaced), common=len(common),
                      common_dynamic=sum(releases[str(order)] > EPS for order in common))
        shifts.append(np.mean([np.subtract(b[i][:2], a[i][:2]) for i in sorted(common)], axis=0))
    values = np.asarray(shifts)
    draws = np.random.default_rng(20261128).integers(0, len(values), size=(10_000, len(values)))
    intervals = np.percentile(values[draws].mean(axis=1), [2.5, 97.5], axis=0).T
    return dict(counts, net=counts["added"] - counts["displaced"],
                delivery_arrival_minutes=dict(mean=values[:, 0].mean(), ci=intervals[0].tolist()),
                onboard_minutes=dict(mean=values[:, 1].mean(), ci=intervals[1].tolist()))


def closing_time():
    results = {}
    for level, arms in GROUPS.items():
        per_arm = {}
        for arm, directory in arms.items():
            deliveries, returns = {}, Counter()
            for row in load(directory):
                key = (row["instance"], row["traffic_replication"])
                dynamic_finish = [data[2] for order, data in delivered(row).items()
                                  if row["releases"][str(order)] > EPS]
                deliveries[key] = sum(finish <= CLOSING + EPS for finish in dynamic_finish)
                departures = {}
                for event in row["log"]:
                    if event["event"] == "trip_start":
                        departures[event["trip"]] = event["time"]
                    elif event["event"] == "return":
                        closed = event["time"] > CLOSING + TIME_TOL
                        long = event["time"] - departures[event["trip"]] > MAX_TRIP + TIME_TOL
                        returns.update(total=1, closing=int(closed), duration=int(long),
                                       both=int(closed and long), either=int(closed or long))
            per_arm[arm] = (deliveries, dict(returns))
        a, b = (per_arm[arm][0] for arm in ("D1", "D2"))
        if a.keys() != b.keys():
            raise ValueError(f"Mismatched traffic replicates in {level}")
        mean, ci = bootstrap({key: b[key] - a[key] for key in a},
                             f"{level}:D2-D1:dynamic_completed")
        results[level] = dict(mean=mean, ci=ci, returns={
            arm: counts for arm, (_, counts) in per_arm.items()})
    return results


if __name__ == "__main__":
    print(json.dumps(dict(order_level=order_level(), closing_time=closing_time()),
                     ensure_ascii=False, indent=2, allow_nan=False))
