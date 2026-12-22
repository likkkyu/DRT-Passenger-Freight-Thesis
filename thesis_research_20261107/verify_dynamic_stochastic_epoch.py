"""Replay the event ledger and the realized stochastic keys of a completed epoch study."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path

from audit_dynamic_events import EPS, audit_dynamic_log
from stochastic_travel import LognormalTravelField
from threshold_model import ThresholdEngine
from verify_dynamic_trip_ledger import verify_trip_ledger
from verify_paired_fleet import fingerprints


def verify(archive):
    protocol = json.loads((archive / "protocol.json").read_text())
    status = json.loads((archive / "status.json").read_text())
    if status["status"] != "complete":
        raise ValueError("The experiment archive is incomplete")
    samples, _ = fingerprints(archive / "cases.pt")
    runs = legs = 0
    close_counts = Counter()
    arm_runs = Counter()
    for name in sorted(status["artifacts"]):
        scene = json.loads((archive / name).read_text())
        index = scene["index"]
        engine = ThresholdEngine(samples[index], protocol["config"], protocol["profile"],
                                 protocol["minimum_orders"], vehicles=9)
        releases = {int(order): time for order, time in scene["releases"].items()}
        deadlines = {int(order): time for order, time in scene["deadlines"].items()}
        for run in scene["rows"]:
            events = run["log"]
            minimum = protocol["minimum_orders"]
            audited = audit_dynamic_log(
                engine, releases, events, protocol["cap"], minimum_orders=minimum,
                answer_deadlines=deadlines, allow_realized_time_violations=True)
            trip_counts = verify_trip_ledger(events, engine.n, minimum=minimum)
            if (trip_counts != (run["trips"], run["completed"])
                    or len(audited["delivered"]) != run["completed"]):
                raise ValueError(f"Inconsistent trip or delivery totals in {name}")
            field = LognormalTravelField(
                protocol["case_seed"] + index, run["replication"], protocol["travel_cv"],
                protocol["travel_correlation"], protocol["travel_block_minutes"])
            traversal = Counter()
            for event in events:
                kind = event["event"]
                if (kind == "service" and event["node"] > engine.n
                        and releases[event["node"] - engine.n] > EPS
                        and event["time"] <= protocol["closing_minutes"] + EPS):
                    close_counts[run["label"]] += 1
                if kind not in {"leg_start", "return_leg_start"}:
                    continue
                vehicle = event["vehicle"]
                target = event["target"] if kind == "leg_start" else 0
                draw = field.draw(event["nominal_travel"], event["time"], event["source"],
                                  target, vehicle, event["trip"], traversal[vehicle])
                if (event["traffic_traversal"] != traversal[vehicle]
                        or draw.block != event["traffic_block"]
                        or abs(draw.actual - event["actual_travel"]) > EPS
                        or abs(draw.multiplier - event["traffic_multiplier"]) > EPS):
                    raise ValueError(f"Realized travel key or value mismatch in {name}")
                traversal[vehicle] += 1
                legs += 1
            runs += 1
            arm_runs[run["label"]] += 1
    if runs != status["trajectories"]:
        raise ValueError("Audited trajectory count differs from the completed grid")
    means = {arm: close_counts[arm] / count for arm, count in arm_runs.items()}
    summary = json.loads((archive / "analysis.json").read_text())
    if means.keys() != summary["primary_means"].keys() or any(
            not math.isclose(mean, summary["primary_means"][arm], abs_tol=EPS)
            for arm, mean in means.items()):
        raise ValueError("Independent closing-time delivery counts differ from analysis")
    return dict(status="passed", trajectories=runs, keyed_travel_draws=legs,
                dynamic_completed_by_closing_counts=dict(close_counts),
                primary_means=means)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(verify(parser.parse_args().archive), indent=2))
