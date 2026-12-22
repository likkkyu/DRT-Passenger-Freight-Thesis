"""Independent raw-event verification of stochastic confirmation results."""

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np

from verify_dynamic_stochastic_screen import raw_metrics


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_stochastic_confirmation_analysis_v1.json"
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
CONTROLS = (
    "dynamic_stochastic_confirmation_d1_c0_v1",
    "dynamic_stochastic_confirmation_d2_c0_v1",
    "dynamic_stochastic_confirmation_b10_c0_v1",
)
EPS = 1e-9
TOLERANCE = 0.006
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261113


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return [json.loads(line) for line in
            (HERE / name / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def rng_for(label):
    digest = hashlib.sha256(f"{BOOTSTRAP_SEED}:{label}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def bootstrap(differences, label):
    cases = sorted({key[0] for key in differences})
    reps = sorted({key[1] for key in differences})
    if len(cases) != 16 or len(reps) != 30:
        raise ValueError("verifier requires 16 cases x 30 replications")
    matrix = np.asarray([[differences[(case, rep)] for rep in reps]
                         for case in cases], dtype=float)
    rng = rng_for(label)
    draws = np.empty(BOOTSTRAP_DRAWS, dtype=float)
    for draw in range(BOOTSTRAP_DRAWS):
        sampled_cases = rng.integers(0, len(cases), size=len(cases))
        values = []
        for case_index in sampled_cases:
            sampled_reps = rng.integers(0, len(reps), size=len(reps))
            values.append(float(matrix[case_index, sampled_reps].mean()))
        draws[draw] = statistics.mean(values)
    return float(matrix.mean()), [float(value) for value in
                                 np.percentile(draws, [2.5, 97.5])]


def promise(delivery_by_row):
    allowed = 10.0 + TOLERANCE
    all_events = [event for events in delivery_by_row.values()
                  for event in events]
    excess = [max(0.0, float(event["change_from_first_promise"]) - allowed)
              for event in all_events]
    positive = [value for value in excess if value > EPS]
    flags = {key: any(float(event["change_from_first_promise"])
                          > allowed + EPS for event in events)
             for key, events in delivery_by_row.items()}
    per_instance = {
        str(case): statistics.mean(flags[(case, rep)] for rep in range(30))
        for case in range(16)}
    return {
        "delivery_services": len(all_events),
        "over_budget": len(positive),
        "over_budget_share": len(positive) / len(all_events),
        "positive_excess_p95": (float(np.percentile(positive, 95))
                                if positive else 0.0),
        "maximum_excess": max(positive, default=0.0),
        "runs_with_over_budget": sum(flags.values()),
        "run_over_budget_share": sum(flags.values()) / len(flags),
        "instances_with_any_over_budget": sum(
            value > 0 for value in per_instance.values()),
        "instance_any_over_budget_share": sum(
            value > 0 for value in per_instance.values()) / len(per_instance),
        "per_instance_run_over_budget_share": per_instance,
    }


def main():
    saved = json.loads(ANALYSIS.read_text())
    data = {}
    b10_delivery = {}
    total_random = 0
    for level, mapping in GROUPS.items():
        data[level] = {}
        for arm, name in mapping.items():
            rows = load(name)
            if len(rows) != 480:
                raise ValueError("expected 480 rows per confirmation arm")
            total_random += len(rows)
            index = {}
            deliveries = {}
            for row in rows:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                if key in index:
                    raise ValueError("duplicate confirmation row")
                metrics, realized = raw_metrics(row)
                metrics.update(
                    pickup_window_violation_rate=(
                        row["realized_time_violations"]["pickup_window"]
                        / row["completed"]),
                    passenger_ride_time_violation_rate=(
                        row["realized_time_violations"]["passenger_ride_time"]
                        / row["passenger_completed"]),
                    return_horizon_violation_rate=(
                        row["realized_time_violations"]["return_horizon"]
                        / row["trips"]),
                )
                index[key] = metrics
                deliveries[key] = realized
            data[level][arm] = index
            if arm == "B10":
                b10_delivery[level] = deliveries

    primary = {}
    safety = {}
    for level in GROUPS:
        primary[level] = {}
        for metric in ("active_trip_insertions", "dynamic_completed"):
            differences = {key: data[level]["D2"][key][metric]
                           - data[level]["D1"][key][metric]
                           for key in data[level]["D2"]}
            mean, interval = bootstrap(
                differences, f"{level}:D2-D1:{metric}")
            expected = saved["paired_d2_minus_d1"][level][metric]
            if abs(mean - expected["mean_difference"]) > EPS:
                raise ValueError(f"primary mean mismatch {level}/{metric}")
            if any(abs(value - target) > EPS for value, target in zip(
                    interval, expected["two_level_bootstrap_95_interval"])):
                raise ValueError(f"primary interval mismatch {level}/{metric}")
            primary[level][metric] = {
                "mean_difference": mean,
                "two_level_bootstrap_95_interval": interval,
            }
        safety[level] = {}
        for metric in ("pickup_window_violation_rate",
                       "passenger_ride_time_violation_rate",
                       "return_horizon_violation_rate"):
            differences = {key: data[level]["D2"][key][metric]
                           - data[level]["D1"][key][metric]
                           for key in data[level]["D2"]}
            mean, interval = bootstrap(
                differences, f"{level}:D2-D1:{metric}")
            expected = saved["paired_d2_minus_d1"][level][metric]
            if (abs(mean - expected["mean_difference"]) > EPS
                    or any(abs(value - target) > EPS
                           for value, target in zip(
                               interval, expected[
                                   "two_level_bootstrap_95_interval"]))):
                raise ValueError(f"safety mismatch {level}/{metric}")
            safety[level][metric] = {
                "mean_difference": mean,
                "two_level_bootstrap_95_interval": interval,
            }

    promises = {}
    for level in GROUPS:
        promises[level] = promise(b10_delivery[level])
        expected = saved["promise_delivery"][level]["B10"]
        for metric, value in promises[level].items():
            target = expected[metric]
            if isinstance(value, dict):
                if value != target:
                    raise ValueError(f"promise mapping mismatch {level}/{metric}")
            elif abs(value - target) > EPS:
                raise ValueError(f"promise mismatch {level}/{metric}")

    classification = (
        "full_confirmation" if all(
            result["two_level_bootstrap_95_interval"][0] > 0
            for level in primary.values() for result in level.values())
        else "not_full_confirmation")
    if classification != saved["frozen_classification"]:
        raise ValueError("frozen classification mismatch")
    controls = sum(len(load(name)) for name in CONTROLS)
    if controls != 48:
        raise ValueError("expected 48 deterministic controls")
    result = {
        "status": "passed",
        "random_rows_verified": total_random,
        "control_rows_verified": controls,
        "analysis_sha256": sha(ANALYSIS),
        "primary": primary,
        "safety": safety,
        "B10_promise": promises,
        "classification": classification,
        "zero_distance_stochastic_arcs_verified": True,
    }
    output = HERE / "dynamic_stochastic_confirmation_verification_v1.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": result["status"], "output": str(output),
        "sha256": sha(output), "random_rows_verified": total_random,
        "control_rows_verified": controls,
        "classification": classification, "primary": primary,
    }, indent=2))


if __name__ == "__main__":
    main()
