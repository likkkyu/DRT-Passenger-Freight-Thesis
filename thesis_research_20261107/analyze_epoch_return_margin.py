"""Describe return risk and paired ride-time tails in the frozen CPU experiment."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_service_recheck import delivered
from analyze_dynamic_stochastic_epoch import ARMS, EPS, TIME_TOL, load, summarize


def inspect_trip(events, early, service, closing, limit):
    departure, = [e["time"] for e in events if e["event"] == "trip_start"]
    returned, = [e["time"] for e in events if e["event"] == "return"]
    accepts = [e for e in events if e["event"] == "accept"]
    last = accepts[-1]
    # Use the archived event order when an assignment and a departure coincide.
    nominal = actual = max(departure, last["time"])
    services = {e["node"]: e for e in events if e["event"] == "service"}
    effects = []
    for leg in events:
        if leg["event"] not in ("leg_start", "return_leg_start"):
            continue
        node = leg.get("target", 0)
        stop = services[node] if node else None
        if leg["sequence"] < last["sequence"]:
            if stop and stop["sequence"] > last["sequence"]:
                nominal = actual = stop["finish"]
            continue
        if abs(actual - leg["time"]) > EPS:
            raise ValueError("Unexplained gap before travel")
        previous_gap = actual - nominal
        actual += leg["actual_travel"]
        nominal += leg["nominal_travel"]
        if stop:
            actual = max(actual, early[node-1]) + service
            nominal = max(nominal, early[node-1]) + service
            if abs(actual - stop["finish"]) > TIME_TOL:
                raise ValueError("Service replay disagrees with archive")
        effects.append(dict(source=leg["source"], target=node,
                            net_delay_minutes=actual-nominal-previous_gap))
    if abs(actual - returned) > TIME_TOL:
        raise ValueError("Return replay disagrees with archive")
    return dict(vehicle=last["vehicle"], trip=last["trip"], departure=departure,
                last_accept=last["time"], enroute_accepts=sum(e["time"] > departure + EPS for e in accepts),
                nominal_return=nominal, actual_return=returned, closing_margin=closing-nominal,
                duration_margin=limit-(nominal-departure), legs_after_last_accept=effects)


def analyze(archive):
    primary = summarize(archive)
    config = load(archive / "protocol.json")
    samples = torch.load(archive / "cases.pt", weights_only=True, map_location="cpu")["data"]
    limit = 60 * config["config"]["MAX_TRIP_TIME"]
    closing = config["closing_minutes"]
    service = 60 * config["config"]["SERVICE_TIME"]
    excess = defaultdict(list)
    late = []
    ride_diffs = []
    for case, sample in enumerate(samples):
        scene = load(archive / f"scenario_{case:03d}.json")
        early = [(float(w[0])-config["config"]["OPERATION_START"])*60 for w in sample["time_windows"]]
        riders = {int(i) for i in scene["releases"] if sample["node_type"][int(i)-1] == 1}
        by_rep = defaultdict(dict)
        for row in scene["rows"]:
            arm, rep = row["label"], row["replication"]
            by_rep[rep][arm] = delivered(dict(row, releases=scene["releases"]))
            trips = defaultdict(list)
            for event in row["log"]:
                if "trip" in event:
                    trips[event["trip"]].append(event)
            for events in trips.values():
                detail = inspect_trip(events, early, service, closing, limit)
                duration = detail["actual_return"]-detail["departure"]
                if duration > limit + TIME_TOL:
                    excess[arm].append(duration-limit)
                if detail["actual_return"] > closing + TIME_TOL:
                    late.append(dict(case=case, replication=rep, arm=arm, **detail))
        for pair in by_rep.values():
            a, b = (pair[arm] for arm in ARMS)
            ride_diffs.extend(b[i][1]-a[i][1] for i in riders & a.keys() & b.keys())
    for arm in ARMS:
        ref = primary["effort_and_return_risk"][arm]
        if len(excess[arm]) != ref["long_trip"] or sum(r["arm"] == arm for r in late) != ref["late_return"]:
            raise ValueError("Trip counts disagree with primary results")
    return dict(common_passenger_order_replications=len(ride_diffs),
                pooled_ride_difference_p90_minutes=float(np.percentile(ride_diffs, 90)),
                max_duration_excess_minutes={a:max(excess[a]) for a in ARMS}, late_returns=late)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(analyze(parser.parse_args().archive), indent=2, allow_nan=False))
