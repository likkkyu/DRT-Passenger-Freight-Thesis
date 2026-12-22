"""Independent verifier for the D2-MP-CG external mechanism analysis."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


EPS = 1e-9
TOLERANCE = 0.006
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261111


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
            if line.strip()]


def active_insertions(row: dict) -> int:
    started = set()
    count = 0
    for event in row["log"]:
        if event["event"] == "trip_start":
            started.add(int(event["trip"]))
        elif (event["event"] == "accept"
              and float(row["releases"][str(event["order"])]) > EPS
              and int(event["trip"]) in started):
            count += 1
    return count


def recompute_bootstrap(values: list[float], label: str) -> dict:
    array = np.asarray(values, dtype=float)
    seed = int.from_bytes(hashlib.sha256(
        f"{BOOTSTRAP_SEED}:{label}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(array), size=(BOOTSTRAP_DRAWS, len(array)))
    draws = array[indices].mean(axis=1)
    return {
        "paired_instances": len(values),
        "differences": values,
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--d2", type=Path, required=True)
    parser.add_argument("--guard", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    analysis = json.loads(args.analysis.read_text())
    arms = {"D2-MP": args.d2, "D2-MP-CG": args.guard}
    loaded = {arm: sorted(rows(folder), key=lambda x: int(x["instance"]))
              for arm, folder in arms.items()}
    if any(len(items) != 16 for items in loaded.values()):
        raise AssertionError("expected 16 rows per arm")
    case_hashes = {arm: sha256(folder / "cases.pt") for arm, folder in arms.items()}
    if len(set(case_hashes.values())) != 1:
        raise AssertionError("cases are not byte-identical")

    for arm, folder in arms.items():
        protocol = json.loads((folder / "protocol.json").read_text())
        summary = json.loads((folder / "summary.json").read_text())
        if bool(protocol.get("commitment_guard", False)) != (arm == "D2-MP-CG"):
            raise AssertionError("guard protocol flag mismatch")
        for filename, key in (("cases.pt", "scenario_sha256"),
                              ("protocol.json", "protocol_sha256"),
                              ("rows.jsonl", "rows_sha256")):
            if sha256(folder / filename) != summary[key]:
                raise AssertionError(f"archived hash mismatch: {arm}/{filename}")

    completed = {}
    active = {}
    dynamic_completed = {}
    service_counts = {}
    guard_totals = None
    for arm, items in loaded.items():
        completed[arm] = []
        active[arm] = []
        dynamic_completed[arm] = []
        all_changes = []
        for row in items:
            delivered = [int(event["node"]) - 50 for event in row["log"]
                         if event["event"] == "service"
                         and int(event["node"]) > 50]
            if len(delivered) != int(row["completed"]):
                raise AssertionError("completed count disagrees with delivery log")
            completed[arm].append(float(len(delivered)))
            active[arm].append(float(active_insertions(row)))
            dynamic_completed[arm].append(float(sum(
                float(row["releases"][str(order)]) > EPS for order in delivered)))
            all_changes.extend(
                float(event["change_from_first_promise"])
                for event in row["commitment_trace"]
                if event["event"] == "service_realized")
        service_counts[arm] = {
            "realizations": len(all_changes),
            "above_tolerance": sum(value > TOLERANCE + EPS for value in all_changes),
            "maximum_change": max(all_changes),
        }
        if arm == "D2-MP-CG":
            keys = items[0]["commitment_guard_stats"]
            guard_totals = {key: sum(
                int(row["commitment_guard_stats"][key]) for row in items)
                for key in keys}
            guard_totals["overall_filter_share"] = (
                guard_totals["candidates_filtered"]
                / guard_totals["candidates_checked"])
            for source in ("active_candidates", "postpromise_pool", "background_pool"):
                guard_totals[f"{source}_filter_share_of_all_checks"] = (
                    guard_totals[f"{source}_filtered"]
                    / guard_totals["candidates_checked"])

    comparisons = {}
    for label, values in {
        "completed": [b - a for a, b in zip(completed["D2-MP"], completed["D2-MP-CG"])],
        "dynamic_completed": [b - a for a, b in zip(
            dynamic_completed["D2-MP"], dynamic_completed["D2-MP-CG"])],
        "active_trip_insertions": [b - a for a, b in zip(
            active["D2-MP"], active["D2-MP-CG"])],
    }.items():
        comparisons[label] = recompute_bootstrap(values, label)
        if comparisons[label] != analysis["paired_D2-MP-CG_minus_D2-MP"][label]:
            raise AssertionError(f"paired analysis mismatch: {label}")

    if guard_totals != analysis["arms"]["D2-MP-CG"]["guard_attempt_counts"]:
        raise AssertionError("guard aggregate mismatch")
    if service_counts["D2-MP-CG"]["above_tolerance"] != 0:
        raise AssertionError("guarded arm has a promise violation")

    output = {
        "passed": True,
        "checked_rows": 32,
        "cases_sha256": next(iter(case_hashes.values())),
        "analysis_sha256": sha256(args.analysis),
        "service_realizations": service_counts,
        "guard_attempt_counts": guard_totals,
        "independently_recomputed": comparisons,
    }
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "passed": True, "checked_rows": 32,
        "output": str(args.output.resolve()), "sha256": sha256(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
