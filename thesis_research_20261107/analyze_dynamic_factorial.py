"""Audit common inputs and summarize the frozen 2x2 dynamic preflight."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path


ARMS = ("d1_earliest", "d2_earliest", "d1_mdw", "d2_mdw")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(folder):
    protocol = json.loads((folder / "protocol.json").read_text())
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines()]
    keyed = {(row["instance"], row["cap"], row["answer_window"]): row
             for row in rows}
    if len(keyed) != len(rows):
        raise ValueError(f"duplicate rows in {folder}")
    return protocol, keyed


def contrast(left, right, metric="completed"):
    values = [left[key][metric] - right[key][metric] for key in sorted(left)]
    return dict(values=values, mean=statistics.mean(values),
                wins=sum(value > 0 for value in values),
                ties=sum(value == 0 for value in values),
                losses=sum(value < 0 for value in values))


def main():
    parser = argparse.ArgumentParser()
    for arm in ARMS:
        parser.add_argument(f"--{arm.replace('_', '-')}", type=Path,
                            required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    folders = {arm: getattr(args, arm) for arm in ARMS}
    loaded = {arm: load(folder) for arm, folder in folders.items()}
    protocols = {arm: value[0] for arm, value in loaded.items()}
    rows = {arm: value[1] for arm, value in loaded.items()}
    scenario_hashes = {arm: sha(folder / "cases.pt")
                       for arm, folder in folders.items()}
    if len(set(scenario_hashes.values())) != 1:
        raise ValueError("factorial arms do not share identical cases")
    keys = set(next(iter(rows.values())))
    if any(set(value) != keys for value in rows.values()):
        raise ValueError("factorial arms do not share identical row keys")
    for key in keys:
        releases = [value[key]["releases"] for value in rows.values()]
        deadlines = [value[key]["answer_deadlines"] for value in rows.values()]
        if any(value != releases[0] for value in releases[1:]):
            raise ValueError(f"release mismatch at {key}")
        if any(value != deadlines[0] for value in deadlines[1:]):
            raise ValueError(f"deadline mismatch at {key}")

    strata = {}
    for cap, window in sorted({(key[1], key[2]) for key in keys}):
        selected = {arm: {key: row for key, row in arm_rows.items()
                          if key[1:] == (cap, window)}
                    for arm, arm_rows in rows.items()}
        route_earliest = contrast(selected["d2_earliest"],
                                  selected["d1_earliest"])
        route_mdw = contrast(selected["d2_mdw"], selected["d1_mdw"])
        schedule_d1 = contrast(selected["d1_mdw"],
                               selected["d1_earliest"])
        schedule_d2 = contrast(selected["d2_mdw"],
                               selected["d2_earliest"])
        interaction_values = [a - b for a, b in zip(
            route_mdw["values"], route_earliest["values"])]
        strata[f"cap{cap}_window{window:g}"] = dict(
            route_effect_earliest=route_earliest,
            route_effect_mdw=route_mdw,
            scheduling_effect_d1=schedule_d1,
            scheduling_effect_d2=schedule_d2,
            interaction=dict(values=interaction_values,
                             mean=statistics.mean(interaction_values)),
            mean_completed={arm: statistics.mean(
                row["completed"] for row in selected[arm].values())
                for arm in ARMS},
            mean_algorithm_seconds={arm: statistics.mean(
                row["algorithm_seconds"] for row in selected[arm].values())
                for arm in ARMS},
            mean_intentional_wait_minutes={arm: statistics.mean(
                row["intentional_wait_minutes"]
                for row in selected[arm].values()) for arm in ARMS},
            max_decision_seconds={arm: max(
                row["max_decision_seconds"] for row in selected[arm].values())
                for arm in ARMS})

    result = dict(
        material_passport=dict(
            material_id="dynamic-factorial-preflight-analysis-20261109",
            material_type="experiment result", status="completed",
            scope="exploratory preflight; not a confirmatory thesis result"),
        common_inputs_verified=True,
        scenario_sha256=next(iter(scenario_hashes.values())),
        arm_scenario_sha256=scenario_hashes,
        releases_and_deadlines_identical=True,
        rows_per_arm={arm: len(value) for arm, value in rows.items()},
        protocol_sha256={arm: sha(folders[arm] / "protocol.json")
                         for arm in ARMS},
        rows_sha256={arm: sha(folders[arm] / "rows.jsonl")
                     for arm in ARMS},
        analyzer_sha256=sha(Path(__file__)),
        strata=strata)
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
