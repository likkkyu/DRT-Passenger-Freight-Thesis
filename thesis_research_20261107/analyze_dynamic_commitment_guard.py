"""Paired external analysis of D2-MP versus its first-promise guard."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch

from analyze_dynamic_insertion_metrics import reconstruct
from analyze_dynamic_operational_metrics import reconstruct_row


EPS = 1e-9
PROMISE_TOLERANCE = 0.006
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261111


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def bootstrap(values: list[float], label: str) -> dict:
    array = np.asarray(values, dtype=float)
    seed = int.from_bytes(hashlib.sha256(
        f"{BOOTSTRAP_SEED}:{label}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    draws = array[indices].mean(axis=1)
    return {
        "paired_instances": len(values),
        "differences": [float(value) for value in values],
        "mean_difference": float(array.mean()),
        "pointwise_95_percent_interval": [
            float(np.percentile(draws, 2.5)),
            float(np.percentile(draws, 97.5)),
        ],
        "positive_zero_negative": [
            int(np.sum(array > EPS)), int(np.sum(np.abs(array) <= EPS)),
            int(np.sum(array < -EPS)),
        ],
    }


def promise_metrics(row: dict) -> dict:
    realized = [event for event in row["commitment_trace"]
                if event["event"] == "service_realized"]
    pickup = [float(event["change_from_first_promise"]) for event in realized
              if event["metric"] == "pickup_start"]
    delivery = [float(event["change_from_first_promise"]) for event in realized
                if event["metric"] == "delivery_arrival"]
    dynamic = {int(order) for order, release in row["releases"].items()
               if float(release) > EPS}
    dynamic_delivery = [float(event["change_from_first_promise"])
                        for event in realized
                        if event["metric"] == "delivery_arrival"
                        and int(event["order"]) in dynamic]
    return {
        "pickup_realizations": len(pickup),
        "delivery_realizations": len(delivery),
        "pickup_above_tolerance": sum(
            value > PROMISE_TOLERANCE + EPS for value in pickup),
        "delivery_above_tolerance": sum(
            value > PROMISE_TOLERANCE + EPS for value in delivery),
        "dynamic_delivery_above_tolerance": sum(
            value > PROMISE_TOLERANCE + EPS for value in dynamic_delivery),
        "maximum_pickup_change": max(pickup, default=None),
        "maximum_delivery_change": max(delivery, default=None),
        "dynamic_delivery_changes": dynamic_delivery,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--d2", type=Path, required=True)
    parser.add_argument("--guard", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    folders = {"D2-MP": args.d2, "D2-MP-CG": args.guard}
    loaded = {}
    common_cases = None
    common_exogenous = None
    artifacts = {}
    for arm, folder in folders.items():
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        rows = load_rows(folder)
        if len(rows) != 16:
            raise ValueError(f"{arm} must contain 16 rows")
        if (protocol["policies"] != ["resequence"]
                or protocol["admissions"] != ["hold_50"]
                or protocol["plan_pool_size"] != 4
                or protocol["caps"] != [5]
                or protocol["answer_windows"] != [45.0]
                or protocol["dynamic_shares"] != [0.5]):
            raise ValueError(f"unexpected frozen factors for {arm}")
        expected_guard = arm == "D2-MP-CG"
        if bool(protocol.get("commitment_guard", False)) != expected_guard:
            raise ValueError(f"guard flag mismatch for {arm}")
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise ValueError(f"hash mismatch for {arm}/{filename}")
        cases_hash = sha256(folder / "cases.pt")
        if common_cases is None:
            common_cases = cases_hash
        elif cases_hash != common_cases:
            raise ValueError("paired arms do not use byte-identical cases")
        exogenous = [{
            "instance": row["instance"], "releases": row["releases"],
            "answer_deadlines": row["answer_deadlines"],
            "reservation_orders": row["reservation_orders"],
        } for row in rows]
        if common_exogenous is None:
            common_exogenous = exogenous
        elif exogenous != common_exogenous:
            raise ValueError("paired exogenous inputs differ")
        samples = torch.load(folder / "cases.pt", map_location="cpu",
                             weights_only=True)["data"]
        loaded[arm] = (protocol, rows, samples)
        artifacts[arm] = {
            "folder": folder.name, "cases_sha256": cases_hash,
            "protocol_sha256": sha256(folder / "protocol.json"),
            "rows_sha256": sha256(folder / "rows.jsonl"),
        }

    per_arm = {}
    per_instance = {}
    metric_names = None
    for arm, (protocol, rows, samples) in loaded.items():
        items = []
        promise_totals = []
        guard_stats = []
        for row in sorted(rows, key=lambda value: int(value["instance"])):
            insertion, _ = reconstruct(row)
            operational = reconstruct_row(
                samples[int(row["instance"])], row,
                float(protocol["turnaround_minutes"]))
            if insertion["active_trip_insertions"] != operational["enroute_acceptances"]:
                raise ValueError("active insertion reconstructions disagree")
            metrics = {
                "completed": float(row["completed"]),
                "dynamic_completed": float(insertion["dynamic_completed"]),
                "active_trip_insertions": float(insertion["active_trip_insertions"]),
                "passenger_completed": float(row["passenger_completed"]),
                "cargo_completed": float(row["cargo_completed"]),
                "trips": float(row["trips"]),
                "total_distance": float(operational["total_distance"]),
                "empty_distance": float(operational["empty_distance"]),
                "distance_per_completed": float(operational["distance_per_completed"]),
                "total_delivery_lateness": float(operational["total_delivery_lateness"]),
                "mean_answer_minutes": float(row["mean_answer_minutes"]),
                "mean_dynamic_accepted_response": float(
                    insertion["mean_dynamic_accepted_response"]),
                "algorithm_seconds": float(row["algorithm_seconds"]),
                "max_decision_seconds": float(row["max_decision_seconds"]),
            }
            metric_names = list(metrics)
            promise = promise_metrics(row)
            items.append({"instance": int(row["instance"]), "metrics": metrics,
                          "promise": promise})
            promise_totals.append(promise)
            guard_stats.append(row.get("commitment_guard_stats", {}))
        per_instance[arm] = items
        per_arm[arm] = {
            "instances": 16,
            "means": {metric: float(statistics.mean(
                item["metrics"][metric] for item in items))
                for metric in metric_names},
            "promise": {
                "pickup_realizations": sum(x["pickup_realizations"] for x in promise_totals),
                "delivery_realizations": sum(x["delivery_realizations"] for x in promise_totals),
                "pickup_above_tolerance": sum(x["pickup_above_tolerance"] for x in promise_totals),
                "delivery_above_tolerance": sum(x["delivery_above_tolerance"] for x in promise_totals),
                "dynamic_delivery_above_tolerance": sum(
                    x["dynamic_delivery_above_tolerance"] for x in promise_totals),
                "maximum_pickup_change": max(
                    x["maximum_pickup_change"] for x in promise_totals),
                "maximum_delivery_change": max(
                    x["maximum_delivery_change"] for x in promise_totals),
            },
        }
        if arm == "D2-MP-CG":
            keys = guard_stats[0]
            totals = {key: sum(int(x[key]) for x in guard_stats) for key in keys}
            totals["overall_filter_share"] = (
                totals["candidates_filtered"] / totals["candidates_checked"])
            for source in ("active_candidates", "postpromise_pool",
                           "background_pool"):
                totals[f"{source}_filter_share_of_all_checks"] = (
                    totals[f"{source}_filtered"] / totals["candidates_checked"])
            per_arm[arm]["guard_attempt_counts"] = totals

    paired = {}
    for metric in metric_names:
        differences = [
            per_instance["D2-MP-CG"][i]["metrics"][metric]
            - per_instance["D2-MP"][i]["metrics"][metric]
            for i in range(16)
        ]
        paired[metric] = bootstrap(differences, metric)

    output = {
        "status": "completed",
        "scope": "External mechanism-and-tradeoff validation; not a superiority claim.",
        "promise_tolerance_minutes": PROMISE_TOLERANCE,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "source_artifacts": artifacts,
        "arms": per_arm,
        "paired_D2-MP-CG_minus_D2-MP": paired,
        "per_instance": per_instance,
        "assertions": {
            "sixteen_byte_identical_common_cases": True,
            "exogenous_inputs_pairwise_identical": True,
            "archived_hashes_match_summaries": True,
            "active_insertion_independent_reconstructions_agree": True,
            "guard_service_violations_zero": (
                per_arm["D2-MP-CG"]["promise"]["pickup_above_tolerance"] == 0
                and per_arm["D2-MP-CG"]["promise"]["delivery_above_tolerance"] == 0),
            "guard_really_filtered_candidates": (
                per_arm["D2-MP-CG"]["guard_attempt_counts"]["candidates_filtered"] > 0),
            "maximum_guard_decision_below_five_seconds": (
                max(item["metrics"]["max_decision_seconds"]
                    for item in per_instance["D2-MP-CG"]) < 5.0),
        },
    }
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": output["status"], "output": str(args.output.resolve()),
        "sha256": sha256(args.output), "assertions": output["assertions"],
        "completed_difference": paired["completed"],
        "active_insertion_difference": paired["active_trip_insertions"],
    }, indent=2))


if __name__ == "__main__":
    main()
