"""Independent verifier for stochastic-execution development evidence."""

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_stochastic_development_analysis_v1.json"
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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(name):
    path = HERE / name / "rows.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()
            if line.strip()]


def row_metrics(row, budget):
    n = len(row["releases"])
    releases = {int(key): float(value) for key, value in row["releases"].items()}
    services = {
        (int(event["vehicle"]), int(event["trip"]), int(event["node"])):
        event for event in row["log"] if event["event"] == "service"}
    vehicles = {vehicle: {"phase": "depot", "trip": None, "leg": None}
                for vehicle in range(int(row["cap"]))}
    active = travelling = waiting = servicing = 0
    delivered = []
    expected_sequence = 0
    last_time = -float("inf")
    for event in row["log"]:
        if int(event["sequence"]) != expected_sequence:
            raise ValueError("event sequence gap")
        expected_sequence += 1
        now = float(event["time"])
        if now < last_time - EPS:
            raise ValueError("event time reversal")
        last_time = now
        kind = event["event"]
        if kind == "trip_start":
            vehicles[int(event["vehicle"])].update(
                phase="ready", trip=int(event["trip"]), leg=None)
        elif kind == "leg_start":
            actual = float(event["actual_travel"])
            nominal = float(event["nominal_travel"])
            if (actual <= 0 or nominal <= 0
                    or abs(now + actual - float(event["arrival"])) > EPS
                    or abs(actual / nominal
                           - float(event["traffic_multiplier"])) > EPS):
                raise ValueError("stochastic leg certificate")
            key = (int(event["vehicle"]), int(event["trip"]),
                   int(event["target"]))
            service = services[key]
            vehicles[key[0]].update(
                phase="committed", trip=key[1],
                leg={"departure": now, "arrival": float(service["arrival"]),
                     "start": float(service["start"]),
                     "finish": float(service["finish"])})
        elif kind == "accept":
            order = int(event["order"])
            vehicle = vehicles[int(event["vehicle"])]
            if releases[order] > EPS and vehicle["trip"] == int(event["trip"]):
                if vehicle["phase"] in {"ready", "committed"}:
                    active += 1
                if vehicle["phase"] == "committed":
                    leg = vehicle["leg"]
                    if now < leg["arrival"] - EPS:
                        travelling += 1
                    elif now < leg["start"] - EPS:
                        waiting += 1
                    elif now < leg["finish"] - EPS:
                        servicing += 1
                    else:
                        raise ValueError("acceptance outside committed interval")
        elif kind == "service":
            node = int(event["node"])
            vehicle = vehicles[int(event["vehicle"])]
            if vehicle["phase"] != "committed":
                raise ValueError("service outside committed phase")
            if node > n:
                delivered.append(node - n)
            vehicle.update(phase="ready", leg=None)
        elif kind == "return_leg_start":
            actual = float(event["actual_travel"])
            nominal = float(event["nominal_travel"])
            if (actual <= 0 or nominal <= 0
                    or abs(now + actual - float(event["returned"])) > EPS
                    or abs(actual / nominal
                           - float(event["traffic_multiplier"])) > EPS):
                raise ValueError("stochastic return certificate")
            vehicles[int(event["vehicle"])]["phase"] = "returning"
        elif kind == "return":
            vehicles[int(event["vehicle"])]["phase"] = "turnaround"
        elif kind == "turnaround_complete":
            vehicles[int(event["vehicle"])].update(
                phase="depot", trip=None, leg=None)
    if any(vehicle["phase"] != "depot" for vehicle in vehicles.values()):
        raise ValueError("vehicle did not terminate at depot")
    dynamic_completed = sum(releases[order] > EPS for order in delivered)
    realized = [event for event in row["commitment_trace"]
                if event["event"] == "service_realized"]
    if any(abs(float(event.get("decomposition_error", 0.0))) > 1e-9
           for event in realized):
        raise ValueError("decomposition mismatch")
    delivery = [event for event in realized
                if event["metric"] == "delivery_arrival"]
    allowed = None if budget is None else budget + TOLERANCE
    excess = ([] if allowed is None else [
        max(0.0, float(event["change_from_first_promise"]) - allowed)
        for event in delivery])
    return {
        "completed": len(delivered),
        "dynamic_completed": dynamic_completed,
        "active_trip_insertions": active,
        "travelling_insertions": travelling,
        "pre_service_waiting_insertions": waiting,
        "servicing_insertions": servicing,
        "delivery_services": len(delivery),
        "delivery_over_budget": (None if allowed is None else
                                 sum(value > EPS for value in excess)),
    }, excess


def main():
    analysis = json.loads(ANALYSIS.read_text())
    recomputed = {}
    total_rows = 0
    b10_excess = {}
    for level, mapping in LEVELS.items():
        recomputed[level] = {}
        for arm, name in mapping.items():
            budget = 10.0 if arm == "B10" else 0.0 if arm == "B0" else None
            raw = load_rows(name)
            total_rows += len(raw)
            index = {}
            excess = []
            for row in raw:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                metrics, values = row_metrics(row, budget)
                index[key] = metrics
                excess.extend(values)
            saved = {(int(item["instance"]), int(item["replication"])):
                     item["metrics"] for item in
                     analysis["levels"][level][arm]["rows"]}
            for key, metrics in index.items():
                for metric in metrics:
                    if metrics[metric] != saved[key][metric]:
                        raise ValueError(f"saved metric mismatch {level}/{arm}/{key}/{metric}")
            recomputed[level][arm] = index
            if arm == "B10":
                b10_excess[level] = excess

    controls = {}
    for arm, name in CONTROLS.items():
        budget = 10.0 if arm == "B10" else 0.0 if arm == "B0" else None
        controls[arm] = {}
        for row in load_rows(name):
            # c=0 logs deliberately have no stochastic leg fields; only the
            # dynamic-completion control is needed here.
            releases = {int(key): float(value)
                        for key, value in row["releases"].items()}
            n = len(releases)
            delivered = [event["node"] - n for event in row["log"]
                         if event["event"] == "service" and event["node"] > n]
            controls[arm][int(row["instance"])] = sum(
                releases[order] > EPS for order in delivered)

    paired = {}
    for level in LEVELS:
        diffs = [
            recomputed[level]["D2"][key]["dynamic_completed"]
            - recomputed[level]["D1"][key]["dynamic_completed"]
            for key in sorted(recomputed[level]["D2"])]
        paired[level] = statistics.mean(diffs)
        expected = analysis["paired"][level]["D2_minus_D1"][
            "dynamic_completed"]["mean"]
        if abs(paired[level] - expected) > EPS:
            raise ValueError("paired D2-D1 mismatch")

    gates = {}
    for level in LEVELS:
        b10 = recomputed[level]["B10"]
        over = sum(item["delivery_over_budget"] for item in b10.values())
        services = sum(item["delivery_services"] for item in b10.values())
        positive = [value for value in b10_excess[level] if value > EPS]
        drops = [
            controls["B10"][case]
            - b10[(case, replication)]["dynamic_completed"]
            for case in range(4) for replication in range(10)]
        gates[level] = {
            "delivery_over_budget_share": over / services,
            "positive_excess_p95": (float(np.percentile(positive, 95))
                                    if positive else 0.0),
            "mean_dynamic_completion_drop_vs_c0": statistics.mean(drops),
        }
        saved = analysis["risk_method_development_gates"][level]
        for key, value in gates[level].items():
            if abs(value - saved[key]) > EPS:
                raise ValueError(f"gate mismatch {level}/{key}")
        triggered = (gates[level]["delivery_over_budget_share"] > .05
                     or gates[level]["positive_excess_p95"] > 2.
                     or gates[level]["mean_dynamic_completion_drop_vs_c0"] > 1.)
        if triggered != saved["triggered"]:
            raise ValueError("gate trigger mismatch")

    result = {
        "status": "passed", "stochastic_rows_verified": total_rows,
        "c0_rows_verified": 16, "paired_d2_minus_d1_dynamic": paired,
        "gates": gates, "analysis_sha256": sha(ANALYSIS),
    }
    output = HERE / "dynamic_stochastic_development_verification_v1.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({**result, "output": str(output), "sha256": sha(output)},
                     indent=2))


if __name__ == "__main__":
    main()
