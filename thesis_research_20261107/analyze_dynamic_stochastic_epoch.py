"""Audit the paired stochastic epoch grid and estimate its frozen endpoint."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np

from analyze_dynamic_service_recheck import delivered
from audit_dynamic_events import EPS, TIME_TOL


ARMS = ("D1-SP", "D2-SP")


def load(path):
    return json.loads(path.read_text())


def summarize(output):
    protocol, status = (load(output / name) for name in ("protocol.json", "status.json"))
    n, reps = protocol["cases"], protocol["replications"]
    if status["status"] != "complete" or status["trajectories"] != n * reps * 2:
        raise ValueError("Run coverage is incomplete")
    if set(status["artifacts"]) != {f"scenario_{index:03d}.json" for index in range(n)}:
        raise ValueError("Scenario artifact grid is incomplete")
    if hashlib.sha256((output / "cases.pt").read_bytes()).hexdigest() != protocol["case_bundle_sha256"]:
        raise ValueError("Case bundle hash mismatch")
    for name, digest in protocol["sources_sha256"].items():
        source = output / "source_snapshot" / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source hash mismatch: {name}")
    counts = {arm: Counter() for arm in ARMS}
    completed = np.zeros((n, reps, len(ARMS), 2), dtype=int)
    shifts = np.full((n, reps, 2), np.nan)
    closing, budget = protocol["closing_minutes"], protocol["budget_seconds"]
    max_trip = 60 * protocol["config"]["MAX_TRIP_TIME"]
    max_elapsed = {arm: 0. for arm in ARMS}
    for index in range(n):
        path = output / f"scenario_{index:03d}.json"
        if hashlib.sha256(path.read_bytes()).hexdigest() != status["artifacts"][path.name]:
            raise ValueError(f"Scenario hash mismatch: {path.name}")
        scene = load(path)
        if scene["index"] != index:
            raise ValueError("Scenario ID mismatch")
        rows = {(row["label"], row["replication"]): row for row in scene["rows"]}
        if len(scene["rows"]) != 2 * reps or set(rows) != {
                (arm, rep) for arm in ARMS for rep in range(reps)}:
            raise ValueError("Missing or duplicate paired run")
        for rep in range(reps):
            orders = []
            for j, arm in enumerate(ARMS):
                row = rows[(arm, rep)]
                if row["budget_seconds"] != budget or row["cap"] != 5 or row["minimum"] != 4:
                    raise ValueError("Candidate search configuration differs from protocol")
                orders.append(delivered(dict(row, releases=scene["releases"])))
                if len(orders[j]) != row["completed"]:
                    raise ValueError("Delivery counts disagree with logged totals")
                dynamic = {i for i in orders[j] if scene["releases"][str(i)] > EPS}
                completed[index, rep, j] = (
                    sum(orders[j][i][2] <= closing + EPS for i in dynamic), len(dynamic))
                if len(dynamic) != row["dynamic_completed"]:
                    raise ValueError("Dynamic completion counts disagree")
                stats = counts[arm]
                epochs = row["epochs"]
                if not epochs:
                    raise ValueError("Missing epoch timing records")
                stats.update(epochs=len(epochs),
                             epoch_overruns=sum(e["elapsed_seconds"] > budget for e in epochs),
                             truncated=sum(e["search_truncated"] for e in epochs))
                max_elapsed[arm] = max(max_elapsed[arm], *(e["elapsed_seconds"] for e in epochs))
                departures = {}
                for event in row["log"]:
                    if event["event"] == "trip_start":
                        departures[event["trip"]] = event["time"]
                    elif event["event"] == "return":
                        missed_close = event["time"] > closing + TIME_TOL
                        exceeded_duration = event["time"] - departures[event["trip"]] > max_trip + TIME_TOL
                        stats.update(returns=1, late_return=int(missed_close),
                                     long_trip=int(exceeded_duration),
                                     any_return_limit=int(missed_close or exceeded_duration))
            a, b = orders
            common = sorted(a.keys() & b.keys())
            if common:
                shifts[index, rep] = np.mean([np.subtract(b[i][:2], a[i][:2]) for i in common], axis=0)
    diffs = completed[:, :, 1] - completed[:, :, 0]
    rng = np.random.default_rng(protocol["bootstrap_seed"])
    draws = protocol["bootstrap_draws"]
    cases = rng.integers(0, n, (draws, n, 1))
    copies = rng.integers(0, reps, (draws, n, reps))
    distribution = diffs[cases, copies, 0].mean((1, 2))
    case_signs = diffs[:, :, 0].mean(axis=1)
    return {
        "mode": protocol["mode"], "cases": n, "replications": reps,
        "primary_means": dict(zip(ARMS, completed[:, :, :, 0].mean((0, 1)).tolist())),
        "dynamic_completed_by_closing_difference": float(diffs[:, :, 0].mean()),
        "primary_ci95": np.percentile(distribution, (2.5, 97.5)).tolist(),
        "primary_case_signs": [int(np.sum(case_signs > 0)), int(np.sum(case_signs == 0)),
                               int(np.sum(case_signs < 0))],
        "eventual_dynamic_completed_difference": float(diffs[:, :, 1].mean()),
        "common_order_mean_arrival_and_ride_shift_minutes":
            np.nanmean(np.nanmean(shifts, axis=1), axis=0).tolist(),
        "replications_without_common_orders": int(np.isnan(shifts[:, :, 0]).sum()),
        "effort_and_return_risk": {arm: dict(counts[arm], max_epoch_seconds=max_elapsed[arm])
                                   for arm in ARMS},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.archive), indent=2, allow_nan=False))
