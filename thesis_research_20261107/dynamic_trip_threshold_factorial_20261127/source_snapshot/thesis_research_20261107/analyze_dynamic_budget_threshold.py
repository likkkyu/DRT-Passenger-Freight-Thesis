"""Recompute paired effects from the frozen budget and dispatch-threshold runs."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from verify_dynamic_trip_ledger import verify_trip_ledger


METRICS = ("dynamic_completed", "active_insertions", "completed", "trips",
           "empty_km", "dynamic_answer_min", "depot_accept_wait_min")


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def values(rows, metric):
    return np.asarray([np.nan if row[metric] is None else row[metric]
                       for row in rows], dtype=float)


def paired(difference, boot):
    mask = np.isfinite(difference)
    valid = difference[mask]
    if not len(valid):
        return None
    samples = difference[boot]
    sample_counts = np.isfinite(samples).sum(axis=1)
    sample_means = np.nansum(samples, axis=1)[sample_counts > 0] / sample_counts[sample_counts > 0]
    return dict(n=len(valid), mean=float(valid.mean()),
                ci95=np.quantile(sample_means, [.025, .975]).tolist(),
                up_same_down=[int(np.sum(valid > 1e-8)),
                              int(np.sum(np.abs(valid) <= 1e-8)),
                              int(np.sum(valid < -1e-8))])


def common_shift(left, right):
    left, right = left["delivery_arrivals"], right["delivery_arrivals"]
    common = left.keys() & right.keys()
    return (sum(left[order] - right[order] for order in sorted(common)) / len(common)
            if common else np.nan)


def verify_row(row, group):
    releases, deadlines = group["releases"], group["deadlines"]
    log = row["log"]
    trips, completed = verify_trip_ledger(log, len(releases), row["minimum"])
    if (row["trips"], row["completed"]) != (trips, completed):
        raise ValueError("aggregate does not match the independent trip ledger")
    served = {str(event["node"] - len(releases)): event["arrival"]
              for event in log if event["event"] == "service" and event["node"] > len(releases)}
    if served != row["delivery_arrivals"]:
        raise ValueError("saved arrival times differ from events")
    decisions = {}
    active = set()
    insertions = 0
    for sequence, event in enumerate(log):
        if event["sequence"] != sequence:
            raise ValueError("sequence mismatch")
        if event["event"] == "trip_start":
            active.add((event["vehicle"], event["trip"]))
        if event["event"] in {"accept", "reject"}:
            order = str(event["order"])
            if order in decisions or not releases[order] - 1e-7 <= event["time"] <= deadlines[order] + 1e-7:
                raise ValueError("invalid response in log")
            decisions[order] = event["event"]
            if event["event"] == "accept" and releases[order] > 0:
                insertions += (event["vehicle"], event["trip"]) in active
    if (decisions.keys() != releases.keys()
            or {order for order, d in decisions.items() if d == "accept"} != served.keys()
            or sum(releases[order] > 0 for order in served) != row["dynamic_completed"]
            or insertions != row["active_insertions"]):
        raise ValueError("aggregate differs from event reconstruction")
    return completed


def summarize(rows, budget):
    result = {}
    for key in METRICS:
        vals = values(rows, key)
        vals = vals[np.isfinite(vals)]
        result[key] = float(vals.mean()) if len(vals) else None
    if budget is not None:
        epochs = [epoch for row in rows for epoch in row["epochs"]]
        seconds = np.array([epoch["elapsed_seconds"] for epoch in epochs])
        if not np.all(np.isfinite(seconds)) or np.min(seconds) < 0:
            raise ValueError("invalid decision time")
        result["timing"] = dict(
            epochs=len(epochs), p95=float(np.quantile(seconds, .95)),
            maximum=float(max(seconds)), over_budget=int(sum(seconds > budget)),
            truncated=sum(epoch["search_truncated"] for epoch in epochs))
    return result


def contrasts(left, right, boot):
    result = {metric: paired(values(left, metric) - values(right, metric), boot)
              for metric in METRICS}
    result["common_delivery_arrival_min"] = paired(
        np.asarray([common_shift(a, b) for a, b in zip(left, right)]), boot)
    return result


def analyze(directory):
    protocol = read(directory / "protocol.json")
    status = read(directory / "status.json")
    if status["status"] != "complete":
        raise ValueError("incomplete experiment")
    if digest(directory / "cases.pt") != protocol["paired_case_sha256"]:
        raise ValueError("case file changed")
    for name, sha in protocol["sources_sha256"].items():
        if digest(directory / "source_snapshot" / name) != sha:
            raise ValueError(f"changed protocol source: {name}")
    grid = {tuple(key) for key in protocol["threshold_grid"]}
    result = dict(mode=protocol["mode"], datasets={}, inputs={})
    records = 0
    for dataset, n in protocol["n_by_dataset"].items():
        arms = {key: [] for key in grid}
        files = [directory / f"{dataset}_{index:03}.json" for index in range(n)]
        for index, path in enumerate(files):
            result["inputs"][path.name] = digest(path)
            group = read(path)
            if group["dataset"] != dataset or group["instance"] != index:
                raise ValueError("incorrect scenario identifier")
            methods = {(row["cap"], row["minimum"], row["label"], row["budget_seconds"]): row
                       for row in group["results"]}
            if set(methods) != grid or len(group["results"]) != len(grid):
                raise ValueError("failed complete pairing")
            for key, row in methods.items():
                verify_row(row, group)
                arms[key].append(row)
                records += 1
        seed = protocol["bootstrap_seed"]
        boot = np.random.default_rng(seed).integers(0, n, size=(protocol["bootstrap_draws"], n))
        summaries = {}
        for cap, minimum, label, limit in sorted(grid):
            summaries[f"{cap}/{minimum}/{label}/{limit}"] = summarize(
                arms[(cap, minimum, label, limit)], limit)
        cells = {}
        for cap, minimum, limit in sorted({(key[0], key[1], key[3]) for key in grid}):
            labels = {"D1-SP": "D0", "D2-SP": "D1-SP",
                      "D2-MP": "D2-SP", "D2-LR": "D2-SP"}
            cells[f"{cap}/{minimum}/{limit}"] = {
                f"{left} minus {right}": contrasts(
                    arms[(cap, minimum, left, limit)], arms[(cap, minimum, right, limit)], boot)
                for left, right in labels.items()
                if (cap, minimum, left, limit) in arms and (cap, minimum, right, limit) in arms}
        interactions = {}
        if protocol["mode"] == "threshold":
            for cap in (3, 5):
                for minimum in (2, 6):
                    for left, right in (("D1-SP", "D0"), ("D2-SP", "D1-SP")):
                        groups = [arms[(cap, m, label, None)] for m in (minimum, 4)
                                  for label in (left, right)]
                        interactions[f"{cap}/{minimum}/{left} minus {right} change from m=4"] = {
                            metric: paired(values(groups[0], metric) - values(groups[1], metric)
                                           - values(groups[2], metric) + values(groups[3], metric), boot)
                            for metric in ("dynamic_completed", "active_insertions")}
        result["datasets"][dataset] = dict(n=n, summaries=summaries,
                                          contrasts=cells, interactions=interactions)
    if records != status["trajectories"] or len(result["inputs"]) != status["scenarios"]:
        raise ValueError("archive totals are inconsistent")
    result["audited_trajectories"] = records
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    (args.directory / "analysis.json").write_text(
        json.dumps(analyze(args.directory), ensure_ascii=False, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
