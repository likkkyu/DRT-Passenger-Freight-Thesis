"""General paired D0/D1/D2-MP analysis for matching dynamic runs."""

import argparse
import json
import random
import statistics
from pathlib import Path

import numpy as np


def rows(folder):
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()]


def ci(values, seed, draws=10000):
    rng = random.Random(seed)
    means = [statistics.mean(rng.choice(values) for _ in values)
             for _ in range(draws)]
    return [float(np.percentile(means, 2.5)),
            float(np.percentile(means, 97.5))]


def describe(values, seed):
    return dict(mean=statistics.mean(values), interval=ci(values, seed),
                wins=sum(value > 0 for value in values),
                ties=sum(value == 0 for value in values),
                losses=sum(value < 0 for value in values),
                minimum=min(values), maximum=max(values))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("d2mp", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    base_protocol = json.loads((args.base / "protocol.json").read_text())
    d2_protocol = json.loads((args.d2mp / "protocol.json").read_text())
    base_summary = json.loads((args.base / "summary.json").read_text())
    d2_summary = json.loads((args.d2mp / "summary.json").read_text())
    if base_summary["scenario_sha256"] != d2_summary["scenario_sha256"]:
        raise ValueError("physical instance mismatch")
    if any(base_protocol[key] != d2_protocol[key] for key in
           ("cases", "dynamic_shares", "caps", "answer_windows",
            "release_seed_base", "dynamic_lead_minutes",
            "release_time_scale")):
        raise ValueError("paired protocol mismatch")

    key = lambda row: (row["instance"], row["dynamic_share"],
                       row["cap"], row["answer_window"])
    data = {}
    for row in rows(args.base):
        data.setdefault(key(row), {})[row["policy"]] = row
    for row in rows(args.d2mp):
        data.setdefault(key(row), {})["d2mp"] = row
    if any(set(group) != {"locked", "insertion", "d2mp"}
           for group in data.values()):
        raise ValueError("incomplete method triple")
    for group in data.values():
        signature = {(json.dumps(row["releases"], sort_keys=True),
                      json.dumps(row["answer_deadlines"], sort_keys=True))
                     for row in group.values()}
        if len(signature) != 1:
            raise ValueError("information mismatch within pair")

    strata = []
    seed = 66110931
    for share in base_protocol["dynamic_shares"]:
        for cap in base_protocol["caps"]:
            for window in base_protocol["answer_windows"]:
                groups = [group for (i, s, c, w), group in data.items()
                          if s == share and c == cap and w == window]
                d10 = [g["insertion"]["completed"] - g["locked"]["completed"]
                       for g in groups]
                d21 = [g["d2mp"]["completed"] - g["insertion"]["completed"]
                       for g in groups]
                strata.append(dict(
                    dynamic_share=share, cap=cap, answer_window=window,
                    cases=len(groups),
                    means={method: statistics.mean(g[method]["completed"]
                                                   for g in groups)
                           for method in ("locked", "insertion", "d2mp")},
                    d1_minus_d0=describe(d10, seed + cap + int(window)),
                    d2mp_minus_d1=describe(d21, seed + 100 + cap + int(window)),
                    mean_seconds={method: statistics.mean(
                        g[method]["algorithm_seconds"] for g in groups)
                        for method in ("locked", "insertion", "d2mp")}))

    fleet = []
    caps = sorted(base_protocol["caps"])
    if len(caps) == 2:
        low, high = caps
        for share in base_protocol["dynamic_shares"]:
            for window in base_protocol["answer_windows"]:
                for method in ("locked", "insertion", "d2mp"):
                    diffs = [
                        data[(instance, share, high, window)][method]["completed"]
                        - data[(instance, share, low, window)][method]["completed"]
                        for instance in range(base_protocol["cases"])]
                    fleet.append(dict(
                        dynamic_share=share, answer_window=window,
                        method=method, high_cap=high, low_cap=low,
                        high_minus_low=describe(
                            diffs, seed + 200 + int(window)
                            + {"locked": 1, "insertion": 2, "d2mp": 3}[method])))

    result = dict(
        status="completed", analysis="paired method and fleet validation",
        scenario_sha256=base_summary["scenario_sha256"],
        independently_audited_rows=(base_summary["independently_audited"]
                                    + d2_summary["independently_audited"]),
        strata=strata, fleet_effects=fleet,
        caveat=("Intervals are pointwise paired percentile bootstraps used for "
                "design validation; no multiplicity correction or final "
                "confirmatory protocol is claimed."))
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
