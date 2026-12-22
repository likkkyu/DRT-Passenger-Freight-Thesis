"""Describe depot conditions at final response, after acceptances in the same epoch."""
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "dynamic_trip_threshold_factorial_20261127"


def classify(run, dynamic):
    busy, pending = set(), set()
    counts = Counter()
    for _, events in groupby(run["log"], key=lambda e: e["time"]):
        rejected = []
        for event in events:
            kind = event["event"]
            if kind == "release":
                pending.add(event["order"])
            elif kind == "accept":
                pending.remove(event["order"])
            elif kind == "trip_start":
                vehicle = event["vehicle"]
                assert vehicle not in busy
                busy.add(vehicle)
            elif kind == "turnaround_complete":
                busy.remove(event["vehicle"])
            elif kind == "reject":
                rejected.append(event["order"])
        for order in rejected:
            if order in dynamic:
                no_vehicle = len(busy) == run["cap"]
                too_few = len(pending) < run["minimum"]
                counts["rejected"] += 1
                counts["no_idle_vehicle"] += no_vehicle
                counts["insufficient_pending"] += too_few
                counts["both"] += no_vehicle and too_few
                counts["neither"] += not (no_vehicle or too_few)
        for order in rejected:
            pending.remove(order)
    assert not pending and counts["rejected"] == len(dynamic) - run["dynamic_completed"]
    return counts


def main():
    totals = defaultdict(Counter)
    seen = set()
    for path in sorted(ARCHIVE.glob("synthetic_*.json")):
        scene = json.loads(path.read_text())
        dynamic = {int(k) for k, release in scene["releases"].items() if release > 0}
        for run in scene["results"]:
            arm = (run["cap"], run["minimum"], run["label"])
            key = (scene["instance"], arm)
            assert key not in seen
            seen.add(key)
            totals[arm].update(classify(run, dynamic))
    assert len(seen) == 576 and len(totals) == 18
    result = [dict(fleet=f, minimum=m, policy=a, **counts)
              for (f, m, a), counts in sorted(totals.items())]
    (HERE / "dynamic_threshold_rejections_20261204.json").write_text(
        json.dumps(result, indent=2) + "\n")
    for row in result:
        if row["fleet"] == 5 and row["policy"] == "D2-SP":
            print(row)


if __name__ == "__main__":
    main()
