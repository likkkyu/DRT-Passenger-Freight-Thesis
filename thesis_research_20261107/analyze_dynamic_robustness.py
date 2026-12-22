"""Analyze the descriptive dynamism-by-urgency robustness experiment.

The four simulation arms share the same synthetic N=50 instances.  All
contrasts are paired by instance; they are descriptive robustness checks and
do not replace the frozen confirmatory contrast.
"""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch

from paired_fleet_study import C


ARMS = ("short_d1", "short_d2", "long_d1", "long_d2")
LEADS = ("short", "long")
METHODS = ("d1", "d2")
METRICS = ("completed", "passenger_completed", "cargo_completed", "trips")
EXPECTED_POLICIES = {"d1": "insertion", "d2": "resequence"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(folder):
    protocol = json.loads((folder / "protocol.json").read_text())
    summary = json.loads((folder / "summary.json").read_text())
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines()]
    keyed = {(row["instance"], float(row["dynamic_share"]), row["cap"],
              float(row["answer_window"])): row for row in rows}
    if summary.get("status") != "completed":
        raise ValueError(f"arm did not complete: {folder}")
    if len(rows) != 96 or len(keyed) != len(rows):
        raise ValueError(f"expected 96 unique rows in {folder}")
    return protocol, summary, keyed


def stream_seed(seed, label):
    digest = hashlib.sha256(f"{seed}:{label}".encode()).digest()
    return int.from_bytes(digest[:8], "little")


def bootstrap_ci(values, seed, label, draws):
    array = np.asarray(values, dtype=float)
    rng = np.random.default_rng(stream_seed(seed, label))
    indices = rng.integers(0, len(array), size=(draws, len(array)))
    means = array[indices].mean(axis=1)
    return [float(value) for value in np.percentile(means, [2.5, 97.5])]


def summarize(values, seed, label, draws):
    values = [float(value) for value in values]
    mean = statistics.mean(values)
    std = statistics.stdev(values) if len(values) > 1 else 0.0
    return dict(
        n=len(values), values=values, mean=mean,
        median=statistics.median(values),
        bootstrap_95_ci=bootstrap_ci(values, seed, label, draws),
        paired_standardized_mean=(mean / std if std else None),
        wins=sum(value > 0 for value in values),
        ties=sum(value == 0 for value in values),
        losses=sum(value < 0 for value in values))


def distribution(values):
    array = np.asarray(values, dtype=float)
    q25, median, q75 = np.percentile(array, [25, 50, 75])
    return dict(n=len(values), min=float(array.min()), q25=float(q25),
                median=float(median), q75=float(q75),
                mean=float(array.mean()), max=float(array.max()))


def row_key(instance, share, cap, window=45.0):
    return instance, float(share), cap, float(window)


def main():
    parser = argparse.ArgumentParser()
    for arm in ARMS:
        parser.add_argument(f"--{arm.replace('_', '-')}", dest=arm,
                            type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bootstrap-draws", type=int, default=10000)
    parser.add_argument("--bootstrap-seed", type=int, default=20261110)
    args = parser.parse_args()
    if args.bootstrap_draws != 10000:
        raise ValueError("the frozen protocol requires 10,000 bootstrap draws")

    folders = {arm: getattr(args, arm) for arm in ARMS}
    loaded = {arm: load(folder) for arm, folder in folders.items()}
    protocols = {arm: loaded[arm][0] for arm in ARMS}
    summaries = {arm: loaded[arm][1] for arm in ARMS}
    rows = {arm: loaded[arm][2] for arm in ARMS}

    case_hashes = {arm: sha(folder / "cases.pt")
                   for arm, folder in folders.items()}
    if len(set(case_hashes.values())) != 1:
        raise ValueError("four arms do not share byte-identical cases")
    keys = set(rows["short_d1"])
    if any(set(rows[arm]) != keys for arm in ARMS):
        raise ValueError("four arms do not share identical treatment keys")
    expected_keys = {(instance, share, cap, 45.0)
                     for instance in range(16)
                     for share in (0.25, 0.5, 0.75)
                     for cap in (5, 6)}
    if keys != expected_keys:
        raise ValueError("unexpected robustness treatment grid")

    # Within each lead regime, D1 and D2 must see exactly the same online
    # information.  Across lead regimes, the reservation sets remain fixed but
    # dynamic release times and consequently answer deadlines intentionally vary.
    for lead in LEADS:
        left, right = rows[f"{lead}_d1"], rows[f"{lead}_d2"]
        for key in sorted(keys):
            for field in ("releases", "answer_deadlines", "reservation_orders"):
                if left[key][field] != right[key][field]:
                    raise ValueError(f"{field} mismatch within {lead} at {key}")
    for key in sorted(keys):
        for method in METHODS:
            short = rows[f"short_{method}"][key]
            long = rows[f"long_{method}"][key]
            if short["reservation_orders"] != long["reservation_orders"]:
                raise ValueError(f"reservation mismatch across leads at {key}")
            if short["policy"] != EXPECTED_POLICIES[method]:
                raise ValueError(f"unexpected {method} policy at {key}")
            if long["policy"] != EXPECTED_POLICIES[method]:
                raise ValueError(f"unexpected {method} policy at {key}")

    # The static reservation sets must shrink as dynamic share rises, preserving
    # a nested comparison rather than redrawing a different order sample.
    nested_checks = 0
    for lead in LEADS:
        arm_rows = rows[f"{lead}_d1"]
        for instance in range(16):
            for cap in (5, 6):
                r25 = set(arm_rows[row_key(instance, 0.25, cap)]["reservation_orders"])
                r50 = set(arm_rows[row_key(instance, 0.5, cap)]["reservation_orders"])
                r75 = set(arm_rows[row_key(instance, 0.75, cap)]["reservation_orders"])
                if not r75.issubset(r50) or not r50.issubset(r25):
                    raise ValueError(f"non-nested reservation sets at {lead}/{instance}/{cap}")
                nested_checks += 1

    cases_payload = torch.load(folders["short_d1"] / "cases.pt",
                               map_location="cpu", weights_only=False)
    samples = cases_payload["data"]
    if len(samples) != 16:
        raise ValueError("expected 16 common cases")

    realized_urgency = {}
    for lead in LEADS:
        realized_urgency[lead] = {}
        canonical = rows[f"{lead}_d1"]
        for share in (0.25, 0.5, 0.75):
            leads = []
            releases = []
            dynamic_counts = []
            for instance, sample in enumerate(samples):
                row = canonical[row_key(instance, share, 5)]
                reservation = set(row["reservation_orders"])
                dynamic = [order for order in range(1, 51)
                           if order not in reservation]
                dynamic_counts.append(len(dynamic))
                for order in dynamic:
                    latest = ((float(sample["time_windows"][order - 1][1])
                               - C["OPERATION_START"]) * 60.0)
                    release = float(row["releases"][str(order)])
                    releases.append(release)
                    leads.append(latest - release)
            realized_urgency[lead][f"share{share:g}"] = dict(
                actual_lead_minutes=distribution(leads),
                release_minutes=distribution(releases),
                near_opening_release_count=sum(value <= 0.01
                                               for value in releases),
                dynamic_orders_per_instance=distribution(dynamic_counts))

    arm_means = {}
    method_contrasts = {}
    urgency_contrasts = {}
    interactions = {}
    for lead in LEADS:
        arm_means[lead] = {}
        method_contrasts[lead] = {}
        for share in (0.25, 0.5, 0.75):
            for cap in (5, 6):
                stratum = f"share{share:g}_cap{cap}"
                arm_means[lead][stratum] = {}
                for method in METHODS:
                    selected = [rows[f"{lead}_{method}"][row_key(i, share, cap)]
                                for i in range(16)]
                    arm_means[lead][stratum][method] = {
                        metric: statistics.mean(row[metric] for row in selected)
                        for metric in METRICS}
                    arm_means[lead][stratum][method].update(
                        mean_algorithm_seconds=statistics.mean(
                            row["algorithm_seconds"] for row in selected),
                        max_decision_seconds=max(
                            row["max_decision_seconds"] for row in selected))
                method_contrasts[lead][stratum] = {}
                for metric in METRICS:
                    values = [
                        rows[f"{lead}_d2"][row_key(i, share, cap)][metric]
                        - rows[f"{lead}_d1"][row_key(i, share, cap)][metric]
                        for i in range(16)]
                    label = f"{lead}:{stratum}:d2_minus_d1:{metric}"
                    method_contrasts[lead][stratum][metric] = summarize(
                        values, args.bootstrap_seed, label, args.bootstrap_draws)

    for method in METHODS:
        urgency_contrasts[method] = {}
        for share in (0.25, 0.5, 0.75):
            for cap in (5, 6):
                stratum = f"share{share:g}_cap{cap}"
                urgency_contrasts[method][stratum] = {}
                for metric in METRICS:
                    values = [
                        rows[f"long_{method}"][row_key(i, share, cap)][metric]
                        - rows[f"short_{method}"][row_key(i, share, cap)][metric]
                        for i in range(16)]
                    label = f"{method}:{stratum}:long_minus_short:{metric}"
                    urgency_contrasts[method][stratum][metric] = summarize(
                        values, args.bootstrap_seed, label, args.bootstrap_draws)

    for share in (0.25, 0.5, 0.75):
        for cap in (5, 6):
            stratum = f"share{share:g}_cap{cap}"
            interactions[stratum] = {}
            for metric in METRICS:
                values = []
                for instance in range(16):
                    key = row_key(instance, share, cap)
                    short_gap = (rows["short_d2"][key][metric]
                                 - rows["short_d1"][key][metric])
                    long_gap = (rows["long_d2"][key][metric]
                                - rows["long_d1"][key][metric])
                    values.append(long_gap - short_gap)
                label = f"{stratum}:method_by_urgency_interaction:{metric}"
                interactions[stratum][metric] = summarize(
                    values, args.bootstrap_seed, label, args.bootstrap_draws)

    result = dict(
        material_passport=dict(
            origin_skill="experiment-agent", origin_mode="validate",
            origin_date="2026-11-10", verification_status="ANALYZED",
            version_label="dynamic_robustness_analysis_v1"),
        scope=("Descriptive synthetic N50 dynamism-by-urgency robustness study; "
               "not a second confirmatory experiment and not an online-optimality certificate."),
        cases_sha256=next(iter(case_hashes.values())),
        arm_cases_sha256=case_hashes,
        common_inputs_verified=True,
        treatment_keys_identical=True,
        releases_deadlines_reservations_identical_within_lead=True,
        reservations_identical_across_leads=True,
        reservation_sets_nested_across_dynamic_shares=True,
        nested_set_checks=nested_checks,
        independently_audited_rows=sum(
            summary["independently_audited"] for summary in summaries.values()),
        bootstrap_draws=args.bootstrap_draws,
        bootstrap_seed=args.bootstrap_seed,
        bootstrap_stream="Independent SHA-256-derived RNG stream per estimand",
        descriptive_comparisons_uncorrected=True,
        dynamic_share_trend_is_nested_descriptive_not_causal=True,
        protocol_sha256={arm: sha(folders[arm] / "protocol.json") for arm in ARMS},
        rows_sha256={arm: sha(folders[arm] / "rows.jsonl") for arm in ARMS},
        analyzer_sha256=sha(Path(__file__)),
        realized_urgency=realized_urgency,
        arm_means=arm_means,
        d2_minus_d1=method_contrasts,
        long_minus_short=urgency_contrasts,
        method_by_urgency_interaction=interactions)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
