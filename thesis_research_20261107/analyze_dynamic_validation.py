"""Paired analysis for the frozen dynamic candidate-method validation."""

import argparse
import json
import random
import statistics
from pathlib import Path

import numpy as np


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def interval(values, seed, draws=10000):
    rng = random.Random(seed)
    means = []
    for _ in range(draws):
        means.append(statistics.mean(rng.choice(values) for _ in values))
    return [float(np.percentile(means, 2.5)),
            float(np.percentile(means, 97.5))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pool1", type=Path)
    parser.add_argument("d2mp", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    base = load(args.pool1 / "rows.jsonl")
    enhanced = load(args.d2mp / "rows.jsonl")
    base_summary = json.loads((args.pool1 / "summary.json").read_text())
    enhanced_summary = json.loads((args.d2mp / "summary.json").read_text())
    if base_summary["scenario_sha256"] != enhanced_summary["scenario_sha256"]:
        raise ValueError("method runs do not share physical instances")

    key = lambda row: (row["instance"], row["dynamic_share"],
                       row["cap"], row["answer_window"])
    methods = {}
    for row in base:
        methods.setdefault(key(row), {})[row["policy"]] = row
    for row in enhanced:
        methods.setdefault(key(row), {})["d2mp"] = row
    if any(set(group) != {"locked", "insertion", "d2mp"}
           for group in methods.values()):
        raise ValueError("incomplete method triple")
    for group in methods.values():
        signatures = {
            (json.dumps(row["releases"], sort_keys=True),
             json.dumps(row["answer_deadlines"], sort_keys=True))
            for row in group.values()
        }
        if len(signatures) != 1:
            raise ValueError("paired methods use different information")

    strata = []
    for share in (0.5, 0.75):
        for cap in (5, 6):
            for window in (15.0, 45.0):
                groups = [group for (instance, s, c, w), group in methods.items()
                          if s == share and c == cap and w == window]
                d10 = [g["insertion"]["completed"] - g["locked"]["completed"]
                       for g in groups]
                d21 = [g["d2mp"]["completed"] - g["insertion"]["completed"]
                       for g in groups]
                strata.append(dict(
                    dynamic_share=share, cap=cap, answer_window=window,
                    cases=len(groups),
                    mean_d0=statistics.mean(g["locked"]["completed"] for g in groups),
                    mean_d1=statistics.mean(g["insertion"]["completed"] for g in groups),
                    mean_d2mp=statistics.mean(g["d2mp"]["completed"] for g in groups),
                    d1_minus_d0=statistics.mean(d10),
                    d1_minus_d0_interval=interval(
                        d10, 1000 + int(share * 100) + cap + int(window)),
                    d2mp_minus_d1=statistics.mean(d21),
                    d2mp_minus_d1_interval=interval(
                        d21, 2000 + int(share * 100) + cap + int(window)),
                    d2mp_wins=sum(value > 0 for value in d21),
                    d2mp_ties=sum(value == 0 for value in d21),
                    d2mp_losses=sum(value < 0 for value in d21),
                    mean_d1_seconds=statistics.mean(
                        g["insertion"]["algorithm_seconds"] for g in groups),
                    mean_d2mp_seconds=statistics.mean(
                        g["d2mp"]["algorithm_seconds"] for g in groups)))

    fleet_duplicate = all(
        methods[(instance, share, 5, window)][policy]["completed"]
        == methods[(instance, share, 6, window)][policy]["completed"]
        for instance in range(24) for share in (0.5, 0.75)
        for window in (15.0, 45.0)
        for policy in ("locked", "insertion", "d2mp"))
    unique = [group for (instance, share, cap, window), group in methods.items()
              if cap == 5]
    d21_unique = [g["d2mp"]["completed"] - g["insertion"]["completed"]
                  for g in unique]
    result = dict(
        status="completed", analysis="exploratory external validation",
        scenario_sha256=base_summary["scenario_sha256"],
        independently_audited_rows=(base_summary["independently_audited"]
                                    + enhanced_summary["independently_audited"]),
        fleet_5_and_6_completed_outcomes_identical=fleet_duplicate,
        strata=strata,
        unique_instance_protocols=96,
        overall_d2mp_minus_d1_cap5_only=statistics.mean(d21_unique),
        overall_interval_cap5_only=interval(d21_unique, 90261109),
        overall_wins_ties_losses_cap5_only=[
            sum(value > 0 for value in d21_unique),
            sum(value == 0 for value in d21_unique),
            sum(value < 0 for value in d21_unique)],
        caveat=("Pointwise percentile bootstrap intervals are descriptive; "
                "calibration selected the method and no multiplicity correction "
                "or real-world answer-window calibration has been applied."))
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
