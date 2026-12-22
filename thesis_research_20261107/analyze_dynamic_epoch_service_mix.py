"""Post hoc service-mix and duration diagnostics for the frozen 50 ms comparison."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_stochastic_epoch import ARMS, EPS, TIME_TOL, load, summarize
from analyze_dynamic_service_recheck import delivered


def analyze(archive):
    primary = summarize(archive)  # validates input hashes, coverage and paired endpoint
    protocol = load(archive / "protocol.json")
    samples = torch.load(archive / "cases.pt", weights_only=True, map_location="cpu")["data"]
    counts = np.zeros((2, 2), dtype=int)  # passenger/freight by gained/displaced
    ride_by_case = []
    excess = {arm: [] for arm in ARMS}
    empty_passenger_pairs = 0
    reservation_max_abs_diff = 0
    for index, sample in enumerate(samples):
        scene = load(archive / f"scenario_{index:03d}.json")
        dynamic = {int(i) for i, release in scene["releases"].items() if release > EPS}
        riders = {int(i) for i in scene["releases"] if sample["node_type"][int(i)-1].item() == 1}
        rows = {(r["label"], r["replication"]): r for r in scene["rows"]}
        ride = []
        for rep in range(protocol["replications"]):
            served, by_close = [], []
            for arm in ARMS:
                row = rows[arm, rep]
                orders = delivered(dict(row, releases=scene["releases"]))
                served.append(orders)
                by_close.append({i for i, times in orders.items()
                                 if times[2] <= protocol["closing_minutes"] + EPS})
                departed = {}
                for e in row["log"]:
                    if e["event"] == "trip_start":
                        departed[e["trip"]] = e["time"]
                    elif e["event"] == "return":
                        over = e["time"] - departed[e["trip"]] - 60 * protocol["config"]["MAX_TRIP_TIME"]
                        if over > TIME_TOL:
                            excess[arm].append(over)
            left, right = by_close
            reservation_max_abs_diff = max(reservation_max_abs_diff,
                                           abs(len(left - dynamic) - len(right - dynamic)))
            for col, group in enumerate(((right-left) & dynamic, (left-right) & dynamic)):
                counts[:, col] += (len(group & riders), len(group - riders))
            a, b = served
            common = a.keys() & b.keys() & riders
            if common:
                ride.append(float(np.mean([b[i][1] - a[i][1] for i in common])))
            else:
                empty_passenger_pairs += 1
        if not ride:
            raise ValueError(f"No common passengers in scene {index}")
        ride_by_case.append(ride)
    n = len(samples)
    rng = np.random.default_rng(protocol["bootstrap_seed"])
    case_indices = rng.integers(n, size=(protocol["bootstrap_draws"], n))
    # Resample paired replications within each selected case, conditional on common riders.
    means = np.empty(case_indices.shape)
    for case, values in enumerate(ride_by_case):
        mask = case_indices == case
        draws = rng.integers(len(values), size=(mask.sum(), len(values)))
        means[mask] = np.asarray(values)[draws].mean(axis=1)
    net = int(sum(counts[:, 0] - counts[:, 1]))
    if not np.isclose(net / (n * protocol["replications"]), primary["dynamic_completed_by_closing_difference"]):
        raise ValueError("Service-mix decomposition differs from primary endpoint")
    return dict(cases=n, replications=protocol["replications"],
                gained_displaced_passenger_freight=counts.tolist(), net=net,
                reservation_max_abs_count_difference=reservation_max_abs_diff,
                common_passenger_ride_mean_minutes=float(np.mean([np.mean(v) for v in ride_by_case])),
                common_passenger_ride_ci95=np.percentile(means.mean(axis=1), [2.5, 97.5]).tolist(),
                empty_passenger_pairs=empty_passenger_pairs,
                over_duration={arm: dict(trips=len(v), median_p95_minutes=np.percentile(v,[50,95]).tolist())
                               for arm,v in excess.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(analyze(parser.parse_args().archive), indent=2, allow_nan=False))
