"""Independent raw-event verifier for the stochastic robustness screen."""

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_stochastic_screen_analysis_v1.json"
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
CONTROLS = (
    "dynamic_stochastic_screen_d1_c0_v1",
    "dynamic_stochastic_screen_d2_c0_v1",
    "dynamic_stochastic_screen_b10_c0_v1",
    "dynamic_stochastic_screen_b00_c0_v1",
)
EPS = 1e-9
TOLERANCE = 0.006
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261112


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return [json.loads(line) for line in
            (HERE / name / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def raw_metrics(row):
    releases = {int(key): float(value)
                for key, value in row["releases"].items()}
    n = len(releases)
    services = {(int(event["vehicle"]), int(event["trip"]),
                 int(event["node"])): event
                for event in row["log"] if event["event"] == "service"}
    vehicles = {vehicle: {"phase": "depot", "trip": None, "leg": None}
                for vehicle in range(int(row["cap"]))}
    delivered = []
    active = travelling = waiting = servicing = 0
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
            state = vehicles[int(event["vehicle"])]
            if state["phase"] != "depot":
                raise ValueError("overlapping trip")
            state.update(phase="ready", trip=int(event["trip"]), leg=None)
        elif kind == "leg_start":
            vehicle = int(event["vehicle"])
            trip = int(event["trip"])
            state = vehicles[vehicle]
            if state["phase"] != "ready" or state["trip"] != trip:
                raise ValueError("invalid leg start")
            nominal = float(event["nominal_travel"])
            actual = float(event["actual_travel"])
            multiplier = float(event["traffic_multiplier"])
            if nominal < 0 or actual < 0:
                raise ValueError("negative stochastic travel")
            if nominal <= EPS:
                if abs(actual) > EPS or abs(multiplier - 1.0) > EPS:
                    raise ValueError("invalid zero-distance stochastic arc")
            elif actual <= 0 or abs(actual / nominal - multiplier) > EPS:
                raise ValueError("invalid stochastic multiplier")
            if abs(now + actual - float(event["arrival"])) > EPS:
                raise ValueError("invalid stochastic arrival")
            key = (vehicle, trip, int(event["target"]))
            service = services[key]
            state.update(
                phase="committed",
                leg={"arrival": float(service["arrival"]),
                     "start": float(service["start"]),
                     "finish": float(service["finish"])})
        elif kind == "accept":
            order = int(event["order"])
            state = vehicles[int(event["vehicle"])]
            if (releases[order] > EPS
                    and state["trip"] == int(event["trip"])
                    and state["phase"] in {"ready", "committed"}):
                active += 1
                if state["phase"] == "committed":
                    leg = state["leg"]
                    if now < leg["arrival"] - EPS:
                        travelling += 1
                    elif now < leg["start"] - EPS:
                        waiting += 1
                    elif now < leg["finish"] - EPS:
                        servicing += 1
                    else:
                        raise ValueError("acceptance outside committed interval")
        elif kind == "service":
            state = vehicles[int(event["vehicle"])]
            if state["phase"] != "committed":
                raise ValueError("service outside committed operation")
            node = int(event["node"])
            if node > n:
                delivered.append(node - n)
            state.update(phase="ready", leg=None)
        elif kind == "return_leg_start":
            state = vehicles[int(event["vehicle"])]
            if state["phase"] != "ready":
                raise ValueError("invalid return start")
            nominal = float(event["nominal_travel"])
            actual = float(event["actual_travel"])
            multiplier = float(event["traffic_multiplier"])
            if nominal < 0 or actual < 0:
                raise ValueError("negative return travel")
            if nominal <= EPS:
                if abs(actual) > EPS or abs(multiplier - 1.0) > EPS:
                    raise ValueError("invalid zero-distance return")
            elif actual <= 0 or abs(actual / nominal - multiplier) > EPS:
                raise ValueError("invalid return multiplier")
            if abs(now + actual - float(event["returned"])) > EPS:
                raise ValueError("invalid stochastic return")
            state.update(phase="returning", leg=None)
        elif kind == "return":
            state = vehicles[int(event["vehicle"])]
            if state["phase"] != "returning":
                raise ValueError("invalid return event")
            state["phase"] = "turnaround"
        elif kind == "turnaround_complete":
            state = vehicles[int(event["vehicle"])]
            if state["phase"] != "turnaround":
                raise ValueError("invalid turnaround")
            state.update(phase="depot", trip=None, leg=None)
        elif kind == "reassign":
            raise ValueError("screen arms must not reassign accepted orders")
    if any(state["phase"] != "depot" for state in vehicles.values()):
        raise ValueError("vehicle did not terminate at depot")
    dynamic_completed = sum(releases[order] > EPS for order in delivered)
    commitment = [event for event in row["commitment_trace"]
                  if event["event"] == "service_realized"
                  and event["metric"] == "delivery_arrival"]
    if len(commitment) != len(delivered):
        raise ValueError("delivery commitment count mismatch")
    if any(abs(float(event["decomposition_error"])) > 1e-8
           for event in commitment):
        raise ValueError("commitment decomposition mismatch")
    return {
        "dynamic_completed": float(dynamic_completed),
        "active_trip_insertions": float(active),
        "travelling_insertions": float(travelling),
        "pre_service_waiting_insertions": float(waiting),
        "servicing_insertions": float(servicing),
    }, commitment


def derived_rng(label):
    digest = hashlib.sha256(f"{BOOTSTRAP_SEED}:{label}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def bootstrap(differences, label):
    cases = sorted({key[0] for key in differences})
    reps = sorted({key[1] for key in differences})
    matrix = np.asarray([[differences[(case, rep)] for rep in reps]
                         for case in cases], dtype=float)
    rng = derived_rng(label)
    draws = np.empty(BOOTSTRAP_DRAWS, dtype=float)
    for draw in range(BOOTSTRAP_DRAWS):
        sampled_cases = rng.integers(0, len(cases), size=len(cases))
        instance_values = []
        for case_index in sampled_cases:
            sampled_reps = rng.integers(0, len(reps), size=len(reps))
            instance_values.append(float(
                matrix[case_index, sampled_reps].mean()))
        draws[draw] = statistics.mean(instance_values)
    return float(matrix.mean()), [float(value) for value in
                                 np.percentile(draws, [2.5, 97.5])]


def b10_promise(delivery_by_row):
    allowed = 10.0 + TOLERANCE
    all_events = [event for events in delivery_by_row.values()
                  for event in events]
    excess = [max(0.0, float(event["change_from_first_promise"]) - allowed)
              for event in all_events]
    positive = [value for value in excess if value > EPS]
    flags = {key: any(float(event["change_from_first_promise"])
                          > allowed + EPS for event in events)
             for key, events in delivery_by_row.items()}
    cases = sorted({key[0] for key in flags})
    per_instance = {
        str(case): statistics.mean(flags[(case, rep)] for rep in range(20))
        for case in cases}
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
    recomputed = {}
    b10_delivery = {}
    total_random = 0
    for level, mapping in GROUPS.items():
        recomputed[level] = {}
        for arm, name in mapping.items():
            rows = load(name)
            if len(rows) != 160:
                raise ValueError("expected 160 rows per random arm")
            total_random += len(rows)
            index = {}
            delivery_index = {}
            for row in rows:
                key = (int(row["instance"]), int(row["traffic_replication"]))
                if key in index:
                    raise ValueError("duplicate random row")
                metrics, delivery = raw_metrics(row)
                index[key] = metrics
                delivery_index[key] = delivery
            recomputed[level][arm] = index
            if arm == "B10":
                b10_delivery[level] = delivery_index

    verified_primary = {}
    for level in GROUPS:
        verified_primary[level] = {}
        for metric in ("dynamic_completed", "active_trip_insertions",
                       "travelling_insertions"):
            differences = {
                key: recomputed[level]["D2"][key][metric]
                - recomputed[level]["D1"][key][metric]
                for key in recomputed[level]["D2"]}
            mean, interval = bootstrap(
                differences, f"{level}:D2-D1:{metric}")
            expected = saved["paired_d2_minus_d1"][level][metric]
            if abs(mean - expected["mean_difference"]) > EPS:
                raise ValueError(f"primary mean mismatch {level}/{metric}")
            if any(abs(value - target) > EPS for value, target in zip(
                    interval, expected["two_level_bootstrap_95_interval"])):
                raise ValueError(f"primary interval mismatch {level}/{metric}")
            verified_primary[level][metric] = {
                "mean_difference": mean,
                "two_level_bootstrap_95_interval": interval,
            }

    promises = {}
    for level in GROUPS:
        promises[level] = b10_promise(b10_delivery[level])
        expected = saved["promise_delivery"][level]["B10"]
        for metric, value in promises[level].items():
            target = expected[metric]
            if isinstance(value, dict):
                if value != target:
                    raise ValueError(f"promise mapping mismatch {level}/{metric}")
            elif abs(value - target) > EPS:
                raise ValueError(f"promise mismatch {level}/{metric}")

    total_controls = sum(len(load(name)) for name in CONTROLS)
    if total_controls != 32:
        raise ValueError("expected 32 deterministic control rows")
    result = {
        "status": "passed",
        "random_rows_verified": total_random,
        "deterministic_control_rows_verified": total_controls,
        "analysis_sha256": sha(ANALYSIS),
        "primary": verified_primary,
        "B10_promise": promises,
        "zero_distance_stochastic_arcs_accepted_only_with_zero_time": True,
    }
    output = HERE / "dynamic_stochastic_screen_verification_v1.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": result["status"], "output": str(output),
        "sha256": sha(output), "random_rows_verified": total_random,
        "control_rows_verified": total_controls,
        "primary": verified_primary,
    }, indent=2))


if __name__ == "__main__":
    main()
