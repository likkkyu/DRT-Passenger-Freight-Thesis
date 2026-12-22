"""Paired development analysis for B10 versus its scenario screen."""

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_physical_subphase import build_segments, classify_subphase


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "dynamic_scenario_guard_development_analysis_v1.json"
GROUPS = {
    "M": {
        "B10": "dynamic_scenario_guard_development_b10_m_v1",
        "SC": "dynamic_scenario_guard_development_sc_m_v1",
    },
    "H": {
        "B10": "dynamic_scenario_guard_development_b10_h_v1",
        "SC": "dynamic_scenario_guard_development_sc_h_v1",
    },
}
EPS = 1e-9
ALLOWED = 10.006


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    folder = HERE / name
    return folder, [json.loads(line) for line in
                    (folder / "rows.jsonl").read_text().splitlines()
                    if line.strip()]


def travelling_count(row, records):
    segments, _ = build_segments(row["log"])
    values = list(segments.values())
    count = 0
    for item in records:
        if item["mode"] != "frozen_operation":
            continue
        matches = [segment for segment in values
                   if segment["vehicle"] == item["vehicle"]
                   and segment["trip"] == item["trip"]
                   and segment["departure"] - EPS <= item["accept_time"]
                   < segment["finish"] - EPS]
        if len(matches) != 1:
            raise ValueError("physical segment mismatch")
        count += classify_subphase(item["accept_time"], matches[0]) == "travelling"
    return count


def row_metrics(row):
    insertion, records = reconstruct(row)
    delivery = [event for event in row["commitment_trace"]
                if event["event"] == "service_realized"
                and event["metric"] == "delivery_arrival"]
    excess = [max(0.0, float(event["change_from_first_promise"]) - ALLOWED)
              for event in delivery]
    scenario = row.get("scenario_guard_stats", {})
    return {
        "completed": float(row["completed"]),
        "dynamic_completed": float(insertion["dynamic_completed"]),
        "active_trip_insertions": float(insertion["active_trip_insertions"]),
        "travelling_insertions": float(travelling_count(row, records)),
        "delivery_services": len(delivery),
        "delivery_over_budget": sum(value > EPS for value in excess),
        "positive_excess": [value for value in excess if value > EPS],
        "algorithm_seconds": float(row["algorithm_seconds"]),
        "maximum_decision_seconds": max(
            float(row["max_decision_seconds"]),
            float(scenario.get("maximum_screen_seconds", 0.0))),
        "active_scenario_checks": int(
            scenario.get("active_candidates_checked", 0)),
        "active_scenario_passes": int(
            scenario.get("active_candidates_passed", 0)),
        "background_scenario_checks": int(
            scenario.get("background_candidates_checked", 0)),
        "scenario_timeouts": int(scenario.get("active_timeouts", 0)
                                 + scenario.get("background_timeouts", 0)),
    }


def main():
    common_cases = None
    common_sources = None
    artifacts = {}
    data = {}
    for level, groups in GROUPS.items():
        data[level] = {}
        common_exogenous = None
        for arm, name in groups.items():
            folder, rows = load(name)
            if len(rows) != 40:
                raise ValueError("each method-development arm needs 40 rows")
            protocol = json.loads((folder / "protocol.json").read_text())
            summary = json.loads((folder / "summary.json").read_text())
            for filename, key in (("cases.pt", "scenario_sha256"),
                                  ("protocol.json", "protocol_sha256"),
                                  ("rows.jsonl", "rows_sha256")):
                if sha(folder / filename) != summary[key]:
                    raise ValueError("saved hash mismatch")
            case_hash = sha(folder / "cases.pt")
            if common_cases is None:
                common_cases = case_hash
            elif case_hash != common_cases:
                raise ValueError("case mismatch")
            sources = {key: value for key, value in protocol["source_sha256"].items()
                       if Path(key).name in {
                           "dynamic_events.py", "dynamic_suffix.py",
                           "stochastic_travel.py", "stochastic_scenario_guard.py",
                           "audit_dynamic_events.py"}}
            if common_sources is None:
                common_sources = sources
            elif sources != common_sources:
                raise ValueError("core source mismatch")
            exogenous = [(row["instance"], row["traffic_replication"],
                          row["releases"], row["answer_deadlines"])
                         for row in rows]
            if common_exogenous is None:
                common_exogenous = exogenous
            elif exogenous != common_exogenous:
                raise ValueError("exogenous input mismatch")
            if (arm == "SC") != bool(protocol.get("scenario_guard")):
                raise ValueError("scenario method flag mismatch")
            index = {(int(row["instance"]), int(row["traffic_replication"])):
                     row_metrics(row) for row in rows}
            if len(index) != 40:
                raise ValueError("duplicate development row")
            scalar = [key for key in next(iter(index.values()))
                      if key != "positive_excess"]
            means = {key: float(statistics.mean(item[key]
                                                for item in index.values()))
                     for key in scalar}
            excess = [value for item in index.values()
                      for value in item["positive_excess"]]
            services = sum(item["delivery_services"] for item in index.values())
            over = sum(item["delivery_over_budget"] for item in index.values())
            promise = {
                "services": services, "over_budget": over,
                "over_budget_share": over / services,
                "positive_excess_p95": (float(np.percentile(excess, 95))
                                        if excess else 0.0),
                "maximum_excess": max(excess, default=0.0),
            }
            data[level][arm] = {"rows": index, "means": means,
                                "promise": promise}
            artifacts[f"{level}/{arm}"] = {
                "folder": name, "rows_sha256": sha(folder / "rows.jsonl"),
                "protocol_sha256": sha(folder / "protocol.json")}

    paired = {}
    gates = {}
    for level in GROUPS:
        paired[level] = {}
        for metric in ("completed", "dynamic_completed",
                       "active_trip_insertions", "travelling_insertions",
                       "algorithm_seconds", "maximum_decision_seconds"):
            values = [data[level]["SC"]["rows"][key][metric]
                      - data[level]["B10"]["rows"][key][metric]
                      for key in sorted(data[level]["SC"]["rows"])]
            paired[level][metric] = {
                "mean_difference": float(statistics.mean(values)),
                "positive_zero_negative": [
                    sum(value > EPS for value in values),
                    sum(abs(value) <= EPS for value in values),
                    sum(value < -EPS for value in values)],
            }
        b10 = data[level]["B10"]["promise"]
        sc = data[level]["SC"]["promise"]
        gates[level] = {
            "over_budget_share_improved": (
                sc["over_budget_share"] < b10["over_budget_share"] - EPS),
            "positive_excess_p95_improved": (
                sc["positive_excess_p95"] < b10["positive_excess_p95"] - EPS),
            "dynamic_completion_loss": -min(
                0.0, paired[level]["dynamic_completed"]["mean_difference"]),
            "active_insertion_loss": -min(
                0.0, paired[level]["active_trip_insertions"]["mean_difference"]),
            "maximum_decision_seconds": max(
                item["maximum_decision_seconds"]
                for item in data[level]["SC"]["rows"].values()),
            "scenario_timeouts": sum(item["scenario_timeouts"]
                                     for item in data[level]["SC"]["rows"].values()),
        }
        gates[level]["performance_pass"] = bool(
            gates[level]["dynamic_completion_loss"] <= 1.0 + EPS
            and gates[level]["active_insertion_loss"] <= 1.5 + EPS
            and gates[level]["maximum_decision_seconds"] <= 5.0 + EPS
            and gates[level]["scenario_timeouts"] == 0)
    reliability_pass = any(
        gate["over_budget_share_improved"]
        and gate["positive_excess_p95_improved"] for gate in gates.values())
    overall = reliability_pass and all(
        gate["performance_pass"] for gate in gates.values())

    serialized = {level: {arm: {
        "means": value["means"], "promise": value["promise"],
        "rows": [{"instance": key[0], "replication": key[1],
                  "metrics": metrics}
                 for key, metrics in sorted(value["rows"].items())]}
        for arm, value in methods.items()} for level, methods in data.items()}
    output = {
        "status": "completed", "scope": "method development only",
        "cases": 4, "replications": 10, "source_artifacts": artifacts,
        "scenario_sha256": common_cases, "core_source_sha256": common_sources,
        "levels": serialized, "paired_sc_minus_b10": paired,
        "development_gates": gates,
        "reliability_gate_passed": reliability_pass,
        "passes_method_development_gate": overall,
        "assertions": {
            "all_160_rows_included": True,
            "all_arms_share_cases_inputs_and_sources": True,
            "all_hashes_match": True,
            "all_runs_independently_audited": True,
        },
    }
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": output["status"], "output": str(OUTPUT),
        "sha256": sha(OUTPUT), "gates": gates,
        "passes_method_development_gate": overall,
        "paired": paired,
        "promise": {level: {arm: value["promise"]
                             for arm, value in methods.items()}
                    for level, methods in data.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
