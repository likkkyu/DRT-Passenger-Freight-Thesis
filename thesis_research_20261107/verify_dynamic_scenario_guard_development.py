"""Independent raw-log verification of the scenario-guard development result."""

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_scenario_guard_development_analysis_v1.json"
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


def load_rows(name):
    path = HERE / name / "rows.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()
            if line.strip()]


def raw_metrics(row):
    releases = {int(key): float(value)
                for key, value in row["releases"].items()}
    n = len(releases)
    vehicles = {vehicle: {"trip": None, "phase": "depot", "leg": None}
                for vehicle in range(int(row["cap"]))}
    delivered = []
    active = travelling = 0
    sequence = 0
    last_time = -float("inf")
    for event in row["log"]:
        if int(event["sequence"]) != sequence:
            raise ValueError("event sequence gap")
        sequence += 1
        now = float(event["time"])
        if now < last_time - EPS:
            raise ValueError("event time reversal")
        last_time = now
        kind = event["event"]
        vehicle = int(event.get("vehicle", 0))
        if kind == "trip_start":
            vehicles[vehicle].update(
                trip=int(event["trip"]), phase="ready", leg=None)
        elif kind == "leg_start":
            actual = float(event["actual_travel"])
            nominal = float(event["nominal_travel"])
            arrival = float(event["arrival"])
            if (actual <= 0.0 or nominal <= 0.0
                    or abs(now + actual - arrival) > EPS
                    or abs(actual / nominal
                           - float(event["traffic_multiplier"])) > EPS):
                raise ValueError("invalid stochastic leg certificate")
            vehicles[vehicle].update(
                phase="travelling",
                leg={"arrival": arrival, "target": int(event["target"])})
        elif kind == "accept":
            order = int(event["order"])
            state = vehicles[vehicle]
            if releases[order] > EPS and state["trip"] == int(event["trip"]):
                if state["phase"] in {"ready", "travelling"}:
                    active += 1
                if state["phase"] == "travelling" and now < state["leg"]["arrival"] - EPS:
                    travelling += 1
        elif kind == "service":
            node = int(event["node"])
            if node > n:
                delivered.append(node - n)
            vehicles[vehicle].update(phase="ready", leg=None)
        elif kind == "return_leg_start":
            actual = float(event["actual_travel"])
            nominal = float(event["nominal_travel"])
            if (actual <= 0.0 or nominal <= 0.0
                    or abs(now + actual - float(event["returned"])) > EPS
                    or abs(actual / nominal
                           - float(event["traffic_multiplier"])) > EPS):
                raise ValueError("invalid stochastic return certificate")
            vehicles[vehicle].update(phase="returning", leg=None)
        elif kind == "return":
            vehicles[vehicle]["phase"] = "turnaround"
        elif kind == "turnaround_complete":
            vehicles[vehicle].update(trip=None, phase="depot", leg=None)
    if any(state["phase"] != "depot" for state in vehicles.values()):
        raise ValueError("unterminated vehicle execution")

    realized = [event for event in row["commitment_trace"]
                if event["event"] == "service_realized"]
    if any(abs(float(event.get("decomposition_error", 0.0))) > EPS
           for event in realized):
        raise ValueError("commitment decomposition mismatch")
    delivery = [event for event in realized
                if event["metric"] == "delivery_arrival"]
    excess = [max(0.0, float(event["change_from_first_promise"]) - ALLOWED)
              for event in delivery]
    stats = row.get("scenario_guard_stats", {})
    return {
        "completed": len(delivered),
        "dynamic_completed": sum(releases[order] > EPS
                                 for order in delivered),
        "active_trip_insertions": active,
        "travelling_insertions": travelling,
        "delivery_services": len(delivery),
        "delivery_over_budget": sum(value > EPS for value in excess),
        "algorithm_seconds": float(row["algorithm_seconds"]),
        "maximum_decision_seconds": max(
            float(row["max_decision_seconds"]),
            float(stats.get("maximum_screen_seconds", 0.0))),
        "scenario_timeouts": int(stats.get("active_timeouts", 0)
                                 + stats.get("background_timeouts", 0)),
    }, [value for value in excess if value > EPS]


def main():
    saved = json.loads(ANALYSIS.read_text())
    recomputed = {}
    promise = {}
    total_rows = 0
    for level, mapping in GROUPS.items():
        recomputed[level] = {}
        promise[level] = {}
        for arm, name in mapping.items():
            rows = load_rows(name)
            if len(rows) != 40:
                raise ValueError("expected 40 rows per arm")
            total_rows += len(rows)
            index = {}
            positive = []
            for row in rows:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                if key in index:
                    raise ValueError("duplicate paired row")
                metrics, excess = raw_metrics(row)
                index[key] = metrics
                positive.extend(excess)
            recomputed[level][arm] = index
            services = sum(item["delivery_services"] for item in index.values())
            over = sum(item["delivery_over_budget"] for item in index.values())
            promise[level][arm] = {
                "services": services,
                "over_budget": over,
                "over_budget_share": over / services,
                "positive_excess_p95": (float(np.percentile(positive, 95))
                                        if positive else 0.0),
                "maximum_excess": max(positive, default=0.0),
            }
            saved_rows = {
                (int(item["instance"]), int(item["replication"])):
                item["metrics"]
                for item in saved["levels"][level][arm]["rows"]}
            for key, metrics in index.items():
                for metric, value in metrics.items():
                    if abs(value - saved_rows[key][metric]) > EPS:
                        raise ValueError(
                            f"saved metric mismatch {level}/{arm}/{key}/{metric}")
            for metric, value in promise[level][arm].items():
                if abs(value - saved["levels"][level][arm]["promise"][metric]) > EPS:
                    raise ValueError(
                        f"saved promise mismatch {level}/{arm}/{metric}")

    paired = {}
    gates = {}
    for level in GROUPS:
        paired[level] = {}
        for metric in ("completed", "dynamic_completed",
                       "active_trip_insertions", "travelling_insertions",
                       "algorithm_seconds", "maximum_decision_seconds"):
            values = [recomputed[level]["SC"][key][metric]
                      - recomputed[level]["B10"][key][metric]
                      for key in sorted(recomputed[level]["SC"])]
            paired[level][metric] = statistics.mean(values)
            expected = saved["paired_sc_minus_b10"][level][metric][
                "mean_difference"]
            if abs(paired[level][metric] - expected) > EPS:
                raise ValueError(f"paired mismatch {level}/{metric}")
        b10 = promise[level]["B10"]
        sc = promise[level]["SC"]
        gates[level] = {
            "over_budget_share_improved": (
                sc["over_budget_share"] < b10["over_budget_share"] - EPS),
            "positive_excess_p95_improved": (
                sc["positive_excess_p95"] < b10["positive_excess_p95"] - EPS),
            "dynamic_completion_loss": -min(
                0.0, paired[level]["dynamic_completed"]),
            "active_insertion_loss": -min(
                0.0, paired[level]["active_trip_insertions"]),
            "maximum_decision_seconds": max(
                item["maximum_decision_seconds"]
                for item in recomputed[level]["SC"].values()),
            "scenario_timeouts": sum(
                item["scenario_timeouts"]
                for item in recomputed[level]["SC"].values()),
        }
        gate_saved = saved["development_gates"][level]
        for metric, value in gates[level].items():
            if isinstance(value, bool):
                if value != gate_saved[metric]:
                    raise ValueError(f"gate mismatch {level}/{metric}")
            elif abs(value - gate_saved[metric]) > EPS:
                raise ValueError(f"gate mismatch {level}/{metric}")
        performance = bool(
            gates[level]["dynamic_completion_loss"] <= 1.0 + EPS
            and gates[level]["active_insertion_loss"] <= 1.5 + EPS
            and gates[level]["maximum_decision_seconds"] <= 5.0 + EPS
            and gates[level]["scenario_timeouts"] == 0)
        if performance != gate_saved["performance_pass"]:
            raise ValueError(f"performance gate mismatch {level}")

    reliability = any(
        gate["over_budget_share_improved"]
        and gate["positive_excess_p95_improved"]
        for gate in gates.values())
    overall = reliability and all(
        saved["development_gates"][level]["performance_pass"]
        for level in GROUPS)
    if reliability != saved["reliability_gate_passed"]:
        raise ValueError("reliability gate mismatch")
    if overall != saved["passes_method_development_gate"]:
        raise ValueError("overall gate mismatch")

    result = {
        "status": "passed",
        "raw_rows_verified": total_rows,
        "analysis_sha256": sha(ANALYSIS),
        "paired_sc_minus_b10": paired,
        "promise": promise,
        "gates": gates,
        "reliability_gate_passed": reliability,
        "passes_method_development_gate": overall,
    }
    output = HERE / "dynamic_scenario_guard_development_verification_v1.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": result["status"], "output": str(output),
        "sha256": sha(output), "raw_rows_verified": total_rows,
        "passes_method_development_gate": overall,
        "paired_dynamic": {level: values["dynamic_completed"]
                           for level, values in paired.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
