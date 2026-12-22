"""Frozen two-level paired analysis of the stochastic robustness screen."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_physical_subphase import build_segments, classify_subphase
from paired_fleet_study import C, PROFILE
from threshold_model import ThresholdEngine


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "dynamic_stochastic_screen_analysis_v1.json"
CASES = HERE / "dynamic_stochastic_screen_d1_m_v1" / "cases.pt"
GROUPS = {
    "M": {
        "D1": "dynamic_stochastic_screen_d1_m_v2_corrected",
        "D2": "dynamic_stochastic_screen_d2_m_v1",
        "B10": "dynamic_stochastic_screen_b10_m_v1",
        "B0": "dynamic_stochastic_screen_b00_m_v1",
    },
    "H": {
        "D1": "dynamic_stochastic_screen_d1_h_v1",
        "D2": "dynamic_stochastic_screen_d2_h_v1",
        "B10": "dynamic_stochastic_screen_b10_h_v1",
        "B0": "dynamic_stochastic_screen_b00_h_v1",
    },
}
CONTROLS = {
    "D1": "dynamic_stochastic_screen_d1_c0_v1",
    "D2": "dynamic_stochastic_screen_d2_c0_v1",
    "B10": "dynamic_stochastic_screen_b10_c0_v1",
    "B0": "dynamic_stochastic_screen_b00_c0_v1",
}
EPS = 1e-9
TOLERANCE = 0.006
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261112
PAIR_METRICS = (
    "completed", "dynamic_completed", "active_trip_insertions",
    "travelling_insertions", "pre_service_waiting_insertions",
    "servicing_insertions", "total_distance", "empty_distance",
    "distance_per_completed", "total_delivery_lateness", "trips",
    "algorithm_seconds", "maximum_decision_seconds",
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(name: str) -> tuple[Path, list[dict]]:
    folder = HERE / name
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines() if line.strip()]
    return folder, rows


def derived_rng(label: str) -> np.random.Generator:
    digest = hashlib.sha256(f"{BOOTSTRAP_SEED}:{label}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def two_level_bootstrap(differences: dict[tuple[int, int], float],
                        label: str) -> dict:
    cases = sorted({key[0] for key in differences})
    replications = sorted({key[1] for key in differences})
    if len(cases) != 8 or len(replications) != 20:
        raise ValueError("two-level bootstrap needs 8 cases x 20 replications")
    matrix = np.asarray([[differences[(case, rep)] for rep in replications]
                         for case in cases], dtype=float)
    rng = derived_rng(label)
    draws = np.empty(BOOTSTRAP_DRAWS, dtype=float)
    for draw in range(BOOTSTRAP_DRAWS):
        sampled_cases = rng.integers(0, len(cases), size=len(cases))
        values = []
        for case_index in sampled_cases:
            sampled_reps = rng.integers(
                0, len(replications), size=len(replications))
            values.append(float(matrix[case_index, sampled_reps].mean()))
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


def operational_metrics(row: dict, sample: dict) -> dict:
    engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
    plain = {key: value.tolist() if hasattr(value, "tolist") else value
             for key, value in sample.items()}
    passenger = {order: int(plain["node_type"][order - 1]) == 1
                 for order in range(1, engine.n + 1)}
    vehicles = {vehicle: {"onboard": set()} for vehicle in range(row["cap"])}
    total = empty = 0.0
    lateness = []
    opening = C["OPERATION_START"]
    for event in row["log"]:
        kind = event["event"]
        if kind == "leg_start":
            vehicle = vehicles[int(event["vehicle"])]
            distance = float(engine.distance[int(event["source"])][
                int(event["target"])])
            total += distance
            if not vehicle["onboard"]:
                empty += distance
        elif kind == "service":
            vehicle = vehicles[int(event["vehicle"])]
            node = int(event["node"])
            order = (node - 1) % engine.n + 1
            if node <= engine.n:
                vehicle["onboard"].add(order)
            else:
                if order not in vehicle["onboard"]:
                    raise ValueError("delivery without onboard order")
                vehicle["onboard"].remove(order)
                latest = (plain["time_windows"][node - 1][1] - opening) * 60
                lateness.append(max(0.0, float(event["arrival"]) - latest))
        elif kind == "return_leg_start":
            vehicle = vehicles[int(event["vehicle"])]
            if vehicle["onboard"]:
                raise ValueError("return with onboard order")
            distance = float(engine.distance[int(event["source"])][0])
            total += distance
            empty += distance
    if any(vehicle["onboard"] for vehicle in vehicles.values()):
        raise ValueError("unterminated onboard ledger")
    return {
        "total_distance": total,
        "empty_distance": empty,
        "empty_share": empty / total if total else 0.0,
        "distance_per_completed": total / row["completed"],
        "total_delivery_lateness": sum(lateness),
        "late_order_share": sum(value > EPS for value in lateness) / len(lateness),
    }


def physical_counts(row: dict, records: list[dict]) -> dict:
    segments, _ = build_segments(row["log"])
    values = list(segments.values())
    counts = {"travelling": 0, "pre_service_waiting": 0, "servicing": 0}
    for record in records:
        if record["mode"] != "frozen_operation":
            continue
        matches = [segment for segment in values
                   if segment["vehicle"] == record["vehicle"]
                   and segment["trip"] == record["trip"]
                   and segment["departure"] - EPS <= record["accept_time"]
                   < segment["finish"] - EPS]
        if len(matches) != 1:
            raise ValueError("physical committed segment mismatch")
        counts[classify_subphase(record["accept_time"], matches[0])] += 1
    return {
        "travelling_insertions": counts["travelling"],
        "pre_service_waiting_insertions": counts["pre_service_waiting"],
        "servicing_insertions": counts["servicing"],
    }


def row_metrics(row: dict, sample: dict) -> tuple[dict, list[dict]]:
    insertion, records = reconstruct(row)
    physical = physical_counts(row, records)
    if sum(physical.values()) != insertion["frozen_operation_insertions"]:
        raise ValueError("physical phases do not partition frozen insertions")
    delivery = [event for event in row["commitment_trace"]
                if event["event"] == "service_realized"
                and event["metric"] == "delivery_arrival"]
    if len(delivery) != row["completed"]:
        raise ValueError("one delivery commitment realization is required")
    if any(abs(float(event["decomposition_error"])) > 1e-8
           for event in delivery):
        raise ValueError("commitment decomposition does not close")
    metrics = {
        "completed": float(row["completed"]),
        "passenger_completed": float(row["passenger_completed"]),
        "cargo_completed": float(row["cargo_completed"]),
        "dynamic_completed": float(insertion["dynamic_completed"]),
        "active_trip_insertions": float(insertion["active_trip_insertions"]),
        **{key: float(value) for key, value in physical.items()},
        "node_ready_insertions": float(insertion["node_ready_insertions"]),
        "trips": float(row["trips"]),
        "algorithm_seconds": float(row["algorithm_seconds"]),
        "maximum_decision_seconds": float(row["max_decision_seconds"]),
        "pickup_window_violations": float(
            row["realized_time_violations"]["pickup_window"]),
        "passenger_ride_time_violations": float(
            row["realized_time_violations"]["passenger_ride_time"]),
        "return_horizon_violations": float(
            row["realized_time_violations"]["return_horizon"]),
        **operational_metrics(row, sample),
    }
    return metrics, delivery


def promise_summary(delivery_by_row: dict[tuple[int, int], list[dict]],
                    budget: float | None) -> dict:
    delivery = [event for events in delivery_by_row.values()
                for event in events]
    total = [float(event["change_from_first_promise"]) for event in delivery]
    planned = [float(event["planned_shift_from_first"]) for event in delivery]
    traffic = [float(event["traffic_residual"]) for event in delivery]
    positive = [value for value in total if value > TOLERANCE + EPS]
    allowed = None if budget is None else budget + TOLERANCE
    excess = ([] if allowed is None else
              [max(0.0, value - allowed) for value in total])

    def p95_positive(values):
        positive_values = [value for value in values if value > EPS]
        return (float(np.percentile(positive_values, 95))
                if positive_values else 0.0)

    result = {
        "delivery_services": len(delivery),
        "positive_adverse_shifts": len(positive),
        "positive_adverse_share": len(positive) / len(delivery),
        "positive_adverse_p95": p95_positive(positive),
        "maximum_adverse_shift": max(positive, default=0.0),
        "mean_raw_total_shift": statistics.mean(total),
        "mean_raw_planned_shift": statistics.mean(planned),
        "mean_raw_traffic_residual": statistics.mean(traffic),
        "positive_planned_shift_p95": p95_positive(planned),
        "positive_traffic_residual_p95": p95_positive(traffic),
        "budget_minutes": budget,
        "over_budget": (None if allowed is None else
                        sum(value > EPS for value in excess)),
        "over_budget_share": (None if allowed is None else
                              sum(value > EPS for value in excess)
                              / len(delivery)),
        "positive_excess_p95": (None if allowed is None else
                                p95_positive(excess)),
        "maximum_excess": (None if allowed is None else
                           max(excess, default=0.0)),
    }
    if allowed is not None:
        row_flags = {
            key: any(float(event["change_from_first_promise"]) > allowed + EPS
                     for event in events)
            for key, events in delivery_by_row.items()}
        cases = sorted({key[0] for key in row_flags})
        per_instance = {
            str(case): statistics.mean(
                row_flags[(case, replication)]
                for replication in sorted(key[1] for key in row_flags
                                          if key[0] == case))
            for case in cases}
        result.update(
            runs_with_over_budget=sum(row_flags.values()),
            run_over_budget_share=sum(row_flags.values()) / len(row_flags),
            instances_with_any_over_budget=sum(value > 0
                                               for value in per_instance.values()),
            instance_any_over_budget_share=(
                sum(value > 0 for value in per_instance.values())
                / len(per_instance)),
            per_instance_run_over_budget_share=per_instance,
        )
    return result


def validate_artifact(folder: Path, expected_rows: int) -> tuple[dict, dict]:
    protocol = json.loads((folder / "protocol.json").read_text())
    summary = json.loads((folder / "summary.json").read_text())
    if (summary["status"] != "completed"
            or summary["independently_audited"] != expected_rows):
        raise ValueError("incomplete or unaudited arm")
    for filename, key in (("cases.pt", "scenario_sha256"),
                          ("protocol.json", "protocol_sha256"),
                          ("rows.jsonl", "rows_sha256")):
        if sha(folder / filename) != summary[key]:
            raise ValueError(f"artifact hash mismatch: {folder.name}/{filename}")
    return protocol, summary


def main() -> None:
    bundle = torch.load(CASES, map_location="cpu", weights_only=True)
    samples = bundle["data"]
    if len(samples) != 8:
        raise ValueError("screen requires eight cases")
    common_case_hash = sha(CASES)
    common_sources = None
    artifacts = {}
    data = {}
    deliveries = {}
    exogenous_reference = None

    for level, mapping in GROUPS.items():
        data[level] = {}
        deliveries[level] = {}
        level_exogenous = None
        for arm, name in mapping.items():
            folder, rows = load_rows(name)
            protocol, summary = validate_artifact(folder, 160)
            if sha(folder / "cases.pt") != common_case_hash:
                raise ValueError("formal arms do not share cases")
            sources = {key: value for key, value in protocol["source_sha256"].items()
                       if Path(key).name in {
                           "dynamic_pilot.py", "dynamic_events.py",
                           "dynamic_suffix.py", "audit_dynamic_events.py",
                           "stochastic_travel.py"}}
            if common_sources is None:
                common_sources = sources
            elif sources != common_sources:
                raise ValueError("core source snapshot mismatch")
            exogenous = [(int(row["instance"]),
                          int(row["traffic_replication"]), row["releases"],
                          row["answer_deadlines"], row["reservation_orders"])
                         for row in rows]
            if level_exogenous is None:
                level_exogenous = exogenous
            elif exogenous != level_exogenous:
                raise ValueError("within-level exogenous mismatch")
            releases_only = [(item[0], item[1], item[2], item[3], item[4])
                             for item in exogenous]
            if exogenous_reference is None:
                exogenous_reference = releases_only
            elif releases_only != exogenous_reference:
                raise ValueError("M/H exogenous requests mismatch")
            index = {}
            delivery_index = {}
            for row in rows:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                if key in index:
                    raise ValueError("duplicate instance-replication row")
                metrics, realized = row_metrics(row, samples[key[0]])
                index[key] = metrics
                delivery_index[key] = realized
            if len(index) != 160:
                raise ValueError("missing formal rows")
            data[level][arm] = index
            deliveries[level][arm] = delivery_index
            artifacts[f"{level}/{arm}"] = {
                "folder": name, "rows_sha256": summary["rows_sha256"],
                "protocol_sha256": summary["protocol_sha256"],
            }

    controls = {}
    control_exogenous = None
    for arm, name in CONTROLS.items():
        folder, rows = load_rows(name)
        protocol, summary = validate_artifact(folder, 8)
        if sha(folder / "cases.pt") != common_case_hash:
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

    arm_summary = {}
    arm_maxima = {}
    realized_violation_totals = {}
    promises = {}
    comparisons = {}
    for level in GROUPS:
        arm_summary[level] = {}
        arm_maxima[level] = {}
        realized_violation_totals[level] = {}
        promises[level] = {}
        for arm in GROUPS[level]:
            rows = data[level][arm]
            metric_names = sorted(next(iter(rows.values())))
            arm_summary[level][arm] = {
                metric: float(statistics.mean(item[metric]
                                              for item in rows.values()))
                for metric in metric_names
            }
            arm_maxima[level][arm] = {
                "algorithm_seconds": max(item["algorithm_seconds"]
                                         for item in rows.values()),
                "maximum_decision_seconds": max(
                    item["maximum_decision_seconds"]
                    for item in rows.values()),
            }
            realized_violation_totals[level][arm] = {
                metric: int(sum(item[metric] for item in rows.values()))
                for metric in ("pickup_window_violations",
                               "passenger_ride_time_violations",
                               "return_horizon_violations")}
            budget = 10.0 if arm == "B10" else 0.0 if arm == "B0" else None
            promises[level][arm] = promise_summary(
                deliveries[level][arm], budget)
        comparisons[level] = {}
        for metric in PAIR_METRICS:
            differences = {
                key: data[level]["D2"][key][metric]
                - data[level]["D1"][key][metric]
                for key in data[level]["D2"]}
            comparisons[level][metric] = two_level_bootstrap(
                differences, f"{level}:D2-D1:{metric}")

    stochastic_vs_c0 = {}
    for level in GROUPS:
        stochastic_vs_c0[level] = {}
        for arm in GROUPS[level]:
            stochastic_vs_c0[level][arm] = {}
            for metric in ("completed", "dynamic_completed",
                           "active_trip_insertions"):
                differences = {
                    key: data[level][arm][key][metric]
                    - controls[arm][key[0]][metric]
                    for key in data[level][arm]}
                stochastic_vs_c0[level][arm][metric] = two_level_bootstrap(
                    differences, f"{level}:{arm}-C0:{metric}")

    directional = {}
    for level in GROUPS:
        dynamic = comparisons[level]["dynamic_completed"]
        active = comparisons[level]["active_trip_insertions"]
        directional[level] = {
            "both_primary_point_estimates_positive": (
                dynamic["mean_difference"] > EPS
                and active["mean_difference"] > EPS),
            "both_primary_intervals_above_zero": (
                dynamic["two_level_bootstrap_95_interval"][0] > 0
                and active["two_level_bootstrap_95_interval"][0] > 0),
        }
    interpretation = {
        "cross_pressure_directionally_robust": all(
            item["both_primary_point_estimates_positive"]
            for item in directional.values()),
        "screen_supports_stable_positive_gain": all(
            item["both_primary_intervals_above_zero"]
            for item in directional.values()),
        "rule": ("stable positive gain requires both D2-D1 primary intervals "
                 "above zero at both M and H; eight cases remain screening"),
    }

    output = {
        "status": "completed",
        "scope": "8-case stochastic robustness screen; not confirmation",
        "cases": 8, "traffic_replications": 20,
        "random_rows": 1280, "deterministic_control_rows": 32,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_design": "resample cases, then replications within case",
        "cases_sha256": common_case_hash,
        "core_source_sha256": common_sources,
        "source_artifacts": artifacts,
        "arm_means": arm_summary,
        "arm_observed_maxima": arm_maxima,
        "realized_time_violation_totals": realized_violation_totals,
        "promise_delivery": promises,
        "paired_d2_minus_d1": comparisons,
        "stochastic_minus_c0": stochastic_vs_c0,
        "frozen_interpretation": interpretation,
        "directional_checks": directional,
        "assertions": {
            "all_1280_random_rows_included": True,
            "all_32_c0_rows_included": True,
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
        "sha256": sha(OUTPUT),
        "primary": {level: {
            metric: comparisons[level][metric]
            for metric in ("dynamic_completed", "active_trip_insertions",
                           "travelling_insertions")}
            for level in GROUPS},
        "interpretation": interpretation,
        "B10": {level: promises[level]["B10"] for level in GROUPS},
    }, indent=2))


if __name__ == "__main__":
    main()
