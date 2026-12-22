"""Frozen paired analysis of the 16-case stochastic confirmation."""

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_stochastic_screen import (
    promise_summary, row_metrics, sha, validate_artifact)


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "dynamic_stochastic_confirmation_analysis_v1.json"
CASES = HERE / "dynamic_stochastic_confirmation_d1_m_v1" / "cases.pt"
GROUPS = {
    "M": {
        "D1": "dynamic_stochastic_confirmation_d1_m_v1",
        "D2": "dynamic_stochastic_confirmation_d2_m_v1",
        "B10": "dynamic_stochastic_confirmation_b10_m_v1",
    },
    "H": {
        "D1": "dynamic_stochastic_confirmation_d1_h_v1",
        "D2": "dynamic_stochastic_confirmation_d2_h_v1",
        "B10": "dynamic_stochastic_confirmation_b10_h_v1",
    },
}
CONTROLS = {
    "D1": "dynamic_stochastic_confirmation_d1_c0_v1",
    "D2": "dynamic_stochastic_confirmation_d2_c0_v1",
    "B10": "dynamic_stochastic_confirmation_b10_c0_v1",
}
EPS = 1e-9
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261113
PRIMARY = ("active_trip_insertions", "dynamic_completed")
PAIR_METRICS = (
    "active_trip_insertions", "dynamic_completed", "completed",
    "travelling_insertions", "pre_service_waiting_insertions",
    "servicing_insertions", "node_ready_insertions", "total_distance",
    "empty_distance", "distance_per_completed", "total_delivery_lateness",
    "late_order_share", "trips", "algorithm_seconds",
    "maximum_decision_seconds",
    "pickup_window_violation_rate", "passenger_ride_time_violation_rate",
    "return_horizon_violation_rate",
)


def load(name):
    folder = HERE / name
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines() if line.strip()]
    return folder, rows


def rng_for(label):
    digest = hashlib.sha256(f"{BOOTSTRAP_SEED}:{label}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def bootstrap(differences, label):
    cases = sorted({key[0] for key in differences})
    reps = sorted({key[1] for key in differences})
    if len(cases) != 16 or len(reps) != 30:
        raise ValueError("confirmation bootstrap needs 16 cases x 30 reps")
    matrix = np.asarray([[differences[(case, rep)] for rep in reps]
                         for case in cases], dtype=float)
    rng = rng_for(label)
    draws = np.empty(BOOTSTRAP_DRAWS, dtype=float)
    for draw in range(BOOTSTRAP_DRAWS):
        sampled_cases = rng.integers(0, len(cases), size=len(cases))
        values = []
        for case_index in sampled_cases:
            sampled_reps = rng.integers(0, len(reps), size=len(reps))
            values.append(float(matrix[
                case_index, sampled_reps].mean()))
        draws[draw] = statistics.mean(values)
    instance_means = matrix.mean(axis=1)
    return {
        "mean_difference": float(matrix.mean()),
        "two_level_bootstrap_95_interval": [
            float(np.percentile(draws, 2.5)),
            float(np.percentile(draws, 97.5)),
        ],
        "instance_mean_differences": [float(value)
                                      for value in instance_means],
        "instance_positive_zero_negative": [
            int(np.sum(instance_means > EPS)),
            int(np.sum(np.abs(instance_means) <= EPS)),
            int(np.sum(instance_means < -EPS)),
        ],
        "row_positive_zero_negative": [
            int(np.sum(matrix > EPS)), int(np.sum(np.abs(matrix) <= EPS)),
            int(np.sum(matrix < -EPS)),
        ],
    }


def add_rates(metrics):
    metrics["pickup_window_violation_rate"] = (
        metrics["pickup_window_violations"] / metrics["completed"])
    metrics["passenger_ride_time_violation_rate"] = (
        metrics["passenger_ride_time_violations"]
        / metrics["passenger_completed"])
    metrics["return_horizon_violation_rate"] = (
        metrics["return_horizon_violations"] / metrics["trips"])
    return metrics


def main():
    bundle = torch.load(CASES, map_location="cpu", weights_only=True)
    samples = bundle["data"]
    if len(samples) != 16:
        raise ValueError("confirmation requires 16 cases")
    case_hash = sha(CASES)
    common_sources = None
    exogenous_reference = None
    data = {}
    deliveries = {}
    artifacts = {}

    for level, mapping in GROUPS.items():
        data[level] = {}
        deliveries[level] = {}
        level_exogenous = None
        for arm, name in mapping.items():
            folder, rows = load(name)
            protocol, summary = validate_artifact(folder, 480)
            if sha(folder / "cases.pt") != case_hash:
                raise ValueError("case file mismatch")
            sources = {key: value for key, value in protocol["source_sha256"].items()
                       if Path(key).name in {
                           "dynamic_pilot.py", "dynamic_events.py",
                           "dynamic_suffix.py", "audit_dynamic_events.py",
                           "stochastic_travel.py"}}
            if common_sources is None:
                common_sources = sources
            elif sources != common_sources:
                raise ValueError("core source mismatch")
            exogenous = [(int(row["instance"]),
                          int(row["traffic_replication"]), row["releases"],
                          row["answer_deadlines"], row["reservation_orders"])
                         for row in rows]
            if level_exogenous is None:
                level_exogenous = exogenous
            elif exogenous != level_exogenous:
                raise ValueError("within-level exogenous mismatch")
            if exogenous_reference is None:
                exogenous_reference = exogenous
            elif exogenous != exogenous_reference:
                raise ValueError("M/H exogenous requests mismatch")
            index = {}
            delivery_index = {}
            for row in rows:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                if key in index:
                    raise ValueError("duplicate confirmation row")
                metrics, realized = row_metrics(row, samples[key[0]])
                index[key] = add_rates(metrics)
                delivery_index[key] = realized
            if len(index) != 480:
                raise ValueError("missing confirmation rows")
            data[level][arm] = index
            deliveries[level][arm] = delivery_index
            artifacts[f"{level}/{arm}"] = {
                "folder": name, "rows_sha256": summary["rows_sha256"],
                "protocol_sha256": summary["protocol_sha256"],
            }

    controls = {}
    control_exogenous = None
    for arm, name in CONTROLS.items():
        folder, rows = load(name)
        protocol, summary = validate_artifact(folder, 16)
        if sha(folder / "cases.pt") != case_hash:
            raise ValueError("control case mismatch")
        sources = {key: value for key, value in protocol["source_sha256"].items()
                   if Path(key).name in {
                       "dynamic_pilot.py", "dynamic_events.py",
                       "dynamic_suffix.py", "audit_dynamic_events.py",
                       "stochastic_travel.py"}}
        if sources != common_sources:
            raise ValueError("control source mismatch")
        exogenous = [(int(row["instance"]), row["releases"],
                      row["answer_deadlines"], row["reservation_orders"])
                     for row in rows]
        if control_exogenous is None:
            control_exogenous = exogenous
        elif exogenous != control_exogenous:
            raise ValueError("control exogenous mismatch")
        index = {}
        for row in rows:
            insertion, _ = reconstruct(row)
            index[int(row["instance"])] = {
                "completed": float(row["completed"]),
                "dynamic_completed": float(insertion["dynamic_completed"]),
                "active_trip_insertions": float(
                    insertion["active_trip_insertions"]),
            }
        controls[arm] = index
        artifacts[f"C0/{arm}"] = {
            "folder": name, "rows_sha256": summary["rows_sha256"],
            "protocol_sha256": summary["protocol_sha256"],
        }

    arm_means = {}
    maxima = {}
    violation_totals = {}
    promises = {}
    d2_minus_d1 = {}
    b10_minus_d2 = {}
    stochastic_minus_c0 = {}
    for level in GROUPS:
        arm_means[level] = {}
        maxima[level] = {}
        violation_totals[level] = {}
        promises[level] = {}
        for arm in GROUPS[level]:
            rows = data[level][arm]
            names = sorted(next(iter(rows.values())))
            arm_means[level][arm] = {
                metric: float(statistics.mean(item[metric]
                                              for item in rows.values()))
                for metric in names}
            maxima[level][arm] = {
                "algorithm_seconds": max(item["algorithm_seconds"]
                                         for item in rows.values()),
                "maximum_decision_seconds": max(
                    item["maximum_decision_seconds"]
                    for item in rows.values()),
            }
            violation_totals[level][arm] = {
                metric: int(sum(item[metric] for item in rows.values()))
                for metric in ("pickup_window_violations",
                               "passenger_ride_time_violations",
                               "return_horizon_violations")}
            promises[level][arm] = promise_summary(
                deliveries[level][arm], 10.0 if arm == "B10" else None)

        d2_minus_d1[level] = {}
        for metric in PAIR_METRICS:
            differences = {key: data[level]["D2"][key][metric]
                           - data[level]["D1"][key][metric]
                           for key in data[level]["D2"]}
            d2_minus_d1[level][metric] = bootstrap(
                differences, f"{level}:D2-D1:{metric}")
        b10_minus_d2[level] = {}
        for metric in ("active_trip_insertions", "dynamic_completed",
                       "completed"):
            differences = {key: data[level]["B10"][key][metric]
                           - data[level]["D2"][key][metric]
                           for key in data[level]["B10"]}
            b10_minus_d2[level][metric] = bootstrap(
                differences, f"{level}:B10-D2:{metric}")
        stochastic_minus_c0[level] = {}
        for arm in GROUPS[level]:
            stochastic_minus_c0[level][arm] = {}
            for metric in ("active_trip_insertions", "dynamic_completed",
                           "completed"):
                differences = {key: data[level][arm][key][metric]
                               - controls[arm][key[0]][metric]
                               for key in data[level][arm]}
                stochastic_minus_c0[level][arm][metric] = bootstrap(
                    differences, f"{level}:{arm}-C0:{metric}")

    primary_checks = {}
    for level in GROUPS:
        primary_checks[level] = {
            metric: {
                "positive_point": d2_minus_d1[level][metric][
                    "mean_difference"] > EPS,
                "interval_above_zero": d2_minus_d1[level][metric][
                    "two_level_bootstrap_95_interval"][0] > 0,
            } for metric in PRIMARY}
    all_points = all(item["positive_point"]
                     for level in primary_checks.values()
                     for item in level.values())
    dynamic_intervals = all(primary_checks[level]["dynamic_completed"][
        "interval_above_zero"] for level in GROUPS)
    all_intervals = all(item["interval_above_zero"]
                        for level in primary_checks.values()
                        for item in level.values())
    if all_intervals:
        classification = "full_confirmation"
    elif dynamic_intervals:
        classification = "outcome_confirmed_mechanism_partially_confirmed"
    elif all_points:
        classification = "directional_evidence_only"
    else:
        classification = "cross_pressure_robustness_not_confirmed"

    output = {
        "status": "completed",
        "scope": "16-case independent stochastic confirmation",
        "cases": 16, "traffic_replications": 30,
        "random_rows": 2880, "control_rows": 48,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_design": "resample cases, then replications within case",
        "cases_sha256": case_hash,
        "core_source_sha256": common_sources,
        "source_artifacts": artifacts,
        "arm_means": arm_means,
        "arm_observed_maxima": maxima,
        "realized_time_violation_totals": violation_totals,
        "promise_delivery": promises,
        "paired_d2_minus_d1": d2_minus_d1,
        "paired_b10_minus_d2": b10_minus_d2,
        "stochastic_minus_c0": stochastic_minus_c0,
        "primary_checks": primary_checks,
        "frozen_classification": classification,
        "multiplicity_caveat": (
            "Intervals are pointwise; the frozen classification is a transparent "
            "interpretation rule, not family-wise-error-controlled testing."),
        "assertions": {
            "all_2880_random_rows_included": True,
            "all_48_control_rows_included": True,
            "all_artifact_hashes_match": True,
            "all_arms_share_cases_exogenous_inputs_and_core_sources": True,
            "all_runs_independently_audited": True,
            "physical_subphases_partition_frozen_insertions": True,
            "commitment_decomposition_closed": True,
        },
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": output["status"], "output": str(OUTPUT),
        "sha256": sha(OUTPUT), "classification": classification,
        "primary": {level: {metric: d2_minus_d1[level][metric]
                            for metric in PRIMARY}
                    for level in GROUPS},
        "safety": {level: {metric: d2_minus_d1[level][metric]
                           for metric in (
                               "pickup_window_violation_rate",
                               "passenger_ride_time_violation_rate",
                               "return_horizon_violation_rate")}
                   for level in GROUPS},
        "B10": {level: promises[level]["B10"] for level in GROUPS},
    }, indent=2))


if __name__ == "__main__":
    main()
