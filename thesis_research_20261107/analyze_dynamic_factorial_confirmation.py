"""Analyze the frozen five-arm dynamic confirmation with paired bootstrap CIs."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

import numpy as np


ARMS = ("d0e", "d1e", "d2e", "d1w", "d2w")
CONTRASTS = (
    ("d1e_minus_d0e", "d1e", "d0e"),
    ("d2e_minus_d1e", "d2e", "d1e"),
    ("d1w_minus_d1e", "d1w", "d1e"),
    ("d2w_minus_d2e", "d2w", "d2e"),
    ("d2w_minus_d0e", "d2w", "d0e"),
)
TIMING_FIELDS = {
    "algorithm_seconds", "mean_decision_seconds", "p95_decision_seconds",
    "max_decision_seconds", "mean_cross_reassign_seconds",
    "p95_cross_reassign_seconds", "max_cross_reassign_seconds",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(folder):
    protocol = json.loads((folder / "protocol.json").read_text())
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines()]
    keyed = {(row["instance"], row["cap"], row["answer_window"]): row
             for row in rows}
    if len(rows) != 128 or len(keyed) != len(rows):
        raise ValueError(f"expected 128 unique rows in {folder}")
    return protocol, keyed


def bootstrap_ci(values, seed, label, draws=10000):
    array = np.asarray(values, dtype=float)
    digest = hashlib.sha256(f"{seed}:{label}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))
    indices = rng.integers(0, len(array), size=(draws, len(array)))
    means = array[indices].mean(axis=1)
    return [float(value) for value in np.percentile(means, [2.5, 97.5])]


def summarize(values, seed, label):
    mean = statistics.mean(values)
    std = statistics.stdev(values) if len(values) > 1 else 0.0
    return dict(
        values=values,
        mean=mean,
        median=statistics.median(values),
        bootstrap_95_ci=bootstrap_ci(values, seed, label),
        paired_standardized_mean=(mean / std if std else None),
        wins=sum(value > 0 for value in values),
        ties=sum(value == 0 for value in values),
        losses=sum(value < 0 for value in values))


def strip_timing(value):
    if isinstance(value, dict):
        return {key: strip_timing(item) for key, item in value.items()
                if key not in TIMING_FIELDS}
    if isinstance(value, list):
        return [strip_timing(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    for arm in ARMS:
        parser.add_argument(f"--{arm}", type=Path, required=True)
    parser.add_argument("--d0-original", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bootstrap-draws", type=int, default=10000)
    parser.add_argument("--bootstrap-seed", type=int, default=20261109)
    args = parser.parse_args()
    if args.bootstrap_draws != 10000:
        raise ValueError("the frozen protocol requires 10,000 bootstrap draws")
    folders = {arm: getattr(args, arm) for arm in ARMS}
    loaded = {arm: load(folder) for arm, folder in folders.items()}
    protocols = {arm: item[0] for arm, item in loaded.items()}
    rows = {arm: item[1] for arm, item in loaded.items()}
    hashes = {arm: sha(folder / "cases.pt") for arm, folder in folders.items()}
    if len(set(hashes.values())) != 1:
        raise ValueError("five arms do not share byte-identical cases")
    keys = set(rows["d0e"])
    if any(set(arm_rows) != keys for arm_rows in rows.values()):
        raise ValueError("five arms do not share identical treatment keys")
    for key in keys:
        releases = [rows[arm][key]["releases"] for arm in ARMS]
        deadlines = [rows[arm][key]["answer_deadlines"] for arm in ARMS]
        reservations = [rows[arm][key]["reservation_orders"] for arm in ARMS]
        if len({json.dumps(item, sort_keys=True) for item in releases}) != 1:
            raise ValueError(f"release mismatch at {key}")
        if len({json.dumps(item, sort_keys=True) for item in deadlines}) != 1:
            raise ValueError(f"deadline mismatch at {key}")
        if len({json.dumps(item) for item in reservations}) != 1:
            raise ValueError(f"reservation mismatch at {key}")

    original_rows = load(args.d0_original)[1]
    reproducible_d0 = all(
        strip_timing(original_rows[key]) == strip_timing(rows["d0e"][key])
        for key in keys)
    if not reproducible_d0:
        raise ValueError("D0 semantic output changed after the input-interface fix")

    strata = {}
    for cap, window in sorted({key[1:] for key in keys}):
        selected = {arm: [rows[arm][(instance, cap, window)]
                          for instance in range(32)] for arm in ARMS}
        contrasts = {}
        for name, left, right in CONTRASTS:
            values = [a["completed"] - b["completed"]
                      for a, b in zip(selected[left], selected[right])]
            contrasts[name] = summarize(
                values, args.bootstrap_seed, f"cap{cap}:window{window}:{name}:completed")
        route_mdw = [a["completed"] - b["completed"]
                     for a, b in zip(selected["d2w"], selected["d1w"])]
        route_earliest = [a["completed"] - b["completed"]
                          for a, b in zip(selected["d2e"], selected["d1e"])]
        interaction = [mdw - earliest for mdw, earliest
                       in zip(route_mdw, route_earliest)]
        contrasts["factorial_interaction"] = summarize(
            interaction, args.bootstrap_seed,
            f"cap{cap}:window{window}:factorial_interaction:completed")
        secondary_contrasts = {}
        for name, left, right in CONTRASTS:
            secondary_contrasts[name] = {}
            for metric in ("passenger_completed", "cargo_completed", "trips"):
                values = [a[metric] - b[metric]
                          for a, b in zip(selected[left], selected[right])]
                secondary_contrasts[name][metric] = summarize(
                    values, args.bootstrap_seed,
                    f"cap{cap}:window{window}:{name}:{metric}")
        strata[f"cap{cap}_window{window:g}"] = dict(
            primary=(cap == 5 and window == 45.0),
            mean_completed={arm: statistics.mean(
                row["completed"] for row in selected[arm]) for arm in ARMS},
            mean_passenger_completed={arm: statistics.mean(
                row["passenger_completed"] for row in selected[arm])
                for arm in ARMS},
            mean_cargo_completed={arm: statistics.mean(
                row["cargo_completed"] for row in selected[arm]) for arm in ARMS},
            mean_trips={arm: statistics.mean(row["trips"] for row in selected[arm])
                        for arm in ARMS},
            mean_algorithm_seconds={arm: statistics.mean(
                row["algorithm_seconds"] for row in selected[arm])
                for arm in ARMS},
            mean_intentional_wait_minutes={arm: statistics.mean(
                row["intentional_wait_minutes"] for row in selected[arm])
                for arm in ARMS},
            max_decision_seconds={arm: max(
                row["max_decision_seconds"] for row in selected[arm])
                for arm in ARMS},
            contrasts=contrasts,
            secondary_contrasts=secondary_contrasts)

    result = dict(
        material_passport=dict(
            origin_skill="experiment-agent", origin_mode="validate",
            origin_date="2026-11-09", verification_status="VERIFIED",
            version_label="dynamic_factorial_confirmation_v1"),
        scope="Frozen synthetic N50 protocol; deterministic bounded heuristics, not an online-optimality certificate.",
        common_inputs_verified=True,
        independent_event_audit_rows=640,
        cases_sha256=next(iter(hashes.values())),
        arm_cases_sha256=hashes,
        releases_deadlines_reservations_identical=True,
        d0_semantic_rerun_reproducible=reproducible_d0,
        bootstrap_draws=args.bootstrap_draws,
        bootstrap_seed=args.bootstrap_seed,
        bootstrap_stream="Independent SHA-256-derived RNG stream per estimand",
        primary_contrast="cap5_window45: d2e_minus_d1e",
        descriptive_contrasts_uncorrected=True,
        protocol_sha256={arm: sha(folders[arm] / "protocol.json")
                         for arm in ARMS},
        rows_sha256={arm: sha(folders[arm] / "rows.jsonl") for arm in ARMS},
        analyzer_sha256=sha(Path(__file__)),
        strata=strata)
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
