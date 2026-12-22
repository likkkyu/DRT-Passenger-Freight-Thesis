"""Descriptive audit of the frozen stochastic-execution development set."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_physical_subphase import build_segments, classify_subphase


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "dynamic_stochastic_development_analysis_v1.json"
LEVELS = {
    "M": {
        "D1": "dynamic_stochastic_development_d1_m_v2_corrected",
        "D2": "dynamic_stochastic_development_d2_m_v2_corrected",
        "B10": "dynamic_stochastic_development_b10_m_v2_corrected",
        "B0": "dynamic_stochastic_development_b00_m_v1",
    },
    "H": {
        "D1": "dynamic_stochastic_development_d1_h_v2_corrected",
        "D2": "dynamic_stochastic_development_d2_h_v2_corrected",
        "B10": "dynamic_stochastic_development_b10_h_v1",
        "B0": "dynamic_stochastic_development_b00_h_v1",
    },
}
CONTROLS = {
    "D1": "dynamic_stochastic_development_d1_c0_v1",
    "D2": "dynamic_stochastic_development_d2_c0_v1",
    "B10": "dynamic_stochastic_development_b10_c0_v1",
    "B0": "dynamic_stochastic_development_b00_c0_v1",
}
EPS = 1e-9
TOLERANCE = 0.006


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def physical_counts(row: dict, insertion_records: list[dict]) -> dict:
    segments, _ = build_segments(row["log"])
    values = list(segments.values())
    counts = {"travelling": 0, "pre_service_waiting": 0, "servicing": 0}
    for item in insertion_records:
        if item["mode"] != "frozen_operation":
            continue
        matches = [segment for segment in values
                   if segment["vehicle"] == int(item["vehicle"])
                   and segment["trip"] == int(item["trip"])
                   and segment["departure"] - EPS <= item["accept_time"]
                   < segment["finish"] - EPS]
        if len(matches) != 1:
            raise ValueError("frozen insertion lacks one physical segment")
        counts[classify_subphase(float(item["accept_time"]), matches[0])] += 1
    return counts


def summarize_row(row: dict, budget: float | None) -> tuple[dict, list[float]]:
    insertion, records = reconstruct(row)
    phases = physical_counts(row, records)
    realized = [event for event in row["commitment_trace"]
                if event["event"] == "service_realized"]
    deliveries = [event for event in realized
                  if event["metric"] == "delivery_arrival"]
    allowed = None if budget is None else budget + TOLERANCE
    excess = ([] if allowed is None else [
        max(0.0, float(event["change_from_first_promise"]) - allowed)
        for event in deliveries])
    if any(abs(float(event.get("decomposition_error", 0.0))) > 1e-9
           for event in realized):
        raise ValueError("promise decomposition does not close")
    violations = row.get("realized_time_violations", {})
    stats = row.get("stochastic_stats", {})
    metrics = {
        "completed": int(row["completed"]),
        "dynamic_completed": int(insertion["dynamic_completed"]),
        "active_trip_insertions": int(insertion["active_trip_insertions"]),
        "frozen_operation_insertions": int(
            insertion["frozen_operation_insertions"]),
        "travelling_insertions": phases["travelling"],
        "pre_service_waiting_insertions": phases["pre_service_waiting"],
        "servicing_insertions": phases["servicing"],
        "delivery_services": len(deliveries),
        "delivery_over_budget": (None if allowed is None else
                                 sum(value > EPS for value in excess)),
        "pickup_window_violations": int(violations.get("pickup_window", 0)),
        "passenger_ride_time_violations": int(
            violations.get("passenger_ride_time", 0)),
        "return_horizon_violations": int(
            violations.get("return_horizon", 0)),
        "realized_commitment_violations": int(
            stats.get("realized_commitment_violations", 0)),
        "guard_exhaustions": int(stats.get("guard_exhaustions", 0)),
        "guard_primary_only": int(stats.get("guard_primary_only", 0)),
        "algorithm_seconds": float(row["algorithm_seconds"]),
        "max_decision_seconds": float(row["max_decision_seconds"]),
    }
    return metrics, excess


def arm_budget(arm: str) -> float | None:
    return 10.0 if arm == "B10" else 0.0 if arm == "B0" else None


def main() -> None:
    artifacts = {}
    common_cases = None
    core_sources = None
    data = {}
    excess_by_level = {level: [] for level in LEVELS}

    for level, mapping in LEVELS.items():
        data[level] = {}
        for arm, name in mapping.items():
            folder = HERE / name
            protocol = json.loads((folder / "protocol.json").read_text())
            summary = json.loads((folder / "summary.json").read_text())
            loaded = rows(folder)
            if len(loaded) != 40:
                raise ValueError(f"{level}/{arm} must contain 40 rows")
            for filename, key in (("cases.pt", "scenario_sha256"),
                                  ("protocol.json", "protocol_sha256"),
                                  ("rows.jsonl", "rows_sha256")):
                if sha256(folder / filename) != summary[key]:
                    raise ValueError(f"hash mismatch {level}/{arm}/{filename}")
            case_hash = sha256(folder / "cases.pt")
            if common_cases is None:
                common_cases = case_hash
            elif case_hash != common_cases:
                raise ValueError("development arms do not share cases")
            selected_sources = {key: value for key, value in
                                protocol["source_sha256"].items()
                                if Path(key).name in {
                                    "dynamic_events.py", "dynamic_suffix.py",
                                    "stochastic_travel.py",
                                    "audit_dynamic_events.py"}}
            if core_sources is None:
                core_sources = selected_sources
            elif selected_sources != core_sources:
                raise ValueError("development arms do not share core sources")
            expected_cv = 0.10 if level == "M" else 0.20
            traffic = protocol["stochastic_traffic"]
            if (abs(float(traffic["coefficient_of_variation"])
                    - expected_cv) > EPS
                    or int(traffic["replications"]) != 10):
                raise ValueError("traffic protocol mismatch")
            index = {}
            all_excess = []
            for row in loaded:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                if key in index:
                    raise ValueError("duplicate instance-replication")
                metrics, excess = summarize_row(row, arm_budget(arm))
                index[key] = metrics
                all_excess.extend(excess)
            if set(index) != {(case, replication) for case in range(4)
                              for replication in range(10)}:
                raise ValueError("incomplete instance-replication grid")
            metric_names = list(next(iter(index.values())))
            means = {metric: float(statistics.mean(
                item[metric] for item in index.values()
                if item[metric] is not None))
                for metric in metric_names
                if any(item[metric] is not None for item in index.values())}
            positive_excess = [value for value in all_excess if value > EPS]
            promise = {
                "delivery_services": sum(item["delivery_services"]
                                         for item in index.values()),
                "delivery_over_budget": (None if arm_budget(arm) is None else
                    sum(item["delivery_over_budget"] for item in index.values())),
                "over_budget_share": (None if arm_budget(arm) is None else
                    sum(item["delivery_over_budget"] for item in index.values())
                    / sum(item["delivery_services"] for item in index.values())),
                "positive_excess_p95": (float(np.percentile(
                    positive_excess, 95)) if positive_excess else 0.0),
                "maximum_excess": max(positive_excess, default=0.0),
            }
            data[level][arm] = {"means": means, "promise": promise,
                                "rows": index}
            if arm == "B10":
                excess_by_level[level] = positive_excess
            artifacts[f"{level}/{arm}"] = {
                "folder": name, "rows_sha256": sha256(folder / "rows.jsonl"),
                "protocol_sha256": sha256(folder / "protocol.json")}

    controls = {}
    for arm, name in CONTROLS.items():
        folder = HERE / name
        loaded = rows(folder)
        if len(loaded) != 4:
            raise ValueError("c=0 control must contain four rows")
        index = {}
        for row in loaded:
            metrics, _ = summarize_row(row, arm_budget(arm))
            index[int(row["instance"])] = metrics
        controls[arm] = index
        artifacts[f"c0/{arm}"] = {
            "folder": name, "rows_sha256": sha256(folder / "rows.jsonl"),
            "protocol_sha256": sha256(folder / "protocol.json")}

    paired = {}
    for level in LEVELS:
        paired[level] = {}
        for left, right in (("D2", "D1"), ("B10", "D2"), ("B10", "B0")):
            label = f"{left}_minus_{right}"
            paired[level][label] = {}
            for metric in ("completed", "dynamic_completed",
                           "active_trip_insertions", "travelling_insertions"):
                diffs = [data[level][left]["rows"][key][metric]
                         - data[level][right]["rows"][key][metric]
                         for key in sorted(data[level][left]["rows"])]
                paired[level][label][metric] = {
                    "mean": float(statistics.mean(diffs)),
                    "positive_zero_negative": [
                        sum(value > 0 for value in diffs),
                        sum(value == 0 for value in diffs),
                        sum(value < 0 for value in diffs)],
                }

    gates = {}
    for level in LEVELS:
        b10 = data[level]["B10"]
        completion_drops = [
            controls["B10"][case]["dynamic_completed"]
            - b10["rows"][(case, replication)]["dynamic_completed"]
            for case in range(4) for replication in range(10)]
        gates[level] = {
            "delivery_over_budget_share": b10["promise"]["over_budget_share"],
            "positive_excess_p95": b10["promise"]["positive_excess_p95"],
            "mean_dynamic_completion_drop_vs_c0": float(
                statistics.mean(completion_drops)),
        }
        gates[level]["triggered"] = bool(
            gates[level]["delivery_over_budget_share"] > 0.05
            or gates[level]["positive_excess_p95"] > 2.0
            or gates[level]["mean_dynamic_completion_drop_vs_c0"] > 1.0)

    serialized_levels = {
        level: {
            arm: {
                "means": value["means"], "promise": value["promise"],
                "rows": [
                    {"instance": key[0], "replication": key[1],
                     "metrics": metrics}
                    for key, metrics in sorted(value["rows"].items())],
            }
            for arm, value in arms.items()}
        for level, arms in data.items()}
    output = {
        "status": "completed", "scope": "semantic development only",
        "cases": 4, "traffic_replications": 10,
        "source_artifacts": artifacts, "core_source_sha256": core_sources,
        "scenario_sha256": common_cases, "levels": serialized_levels,
        "c0_controls": controls, "paired": paired,
        "risk_method_development_gates": gates,
        "assertions": {
            "all_320_stochastic_rows_included": True,
            "all_16_c0_rows_included": True,
            "all_stochastic_arms_share_cases": True,
            "all_stochastic_arms_share_core_sources": True,
            "all_saved_hashes_match": True,
            "all_promise_decompositions_close": True,
            "not_an_effect_estimate": True,
        },
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": output["status"], "output": str(OUTPUT),
        "sha256": sha256(OUTPUT), "gates": gates,
        "paired": paired,
        "arm_means": {level: {arm: value["means"]
                               for arm, value in arms.items()}
                      for level, arms in data.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
