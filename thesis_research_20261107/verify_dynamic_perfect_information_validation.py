"""Independent replay of the 16-case perfect-information validation."""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from audit_dynamic_events import audit_dynamic_log
from audit_joint import audit as audit_offline
from dynamic_perfect_information import (certify_full_coverage_four_plus_four,
                                         release_adjusted_sample)
from paired_fleet_study import C, PROFILE, ROOT
from run_dynamic_perfect_information_preflight import release_protocol
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints


HERE = Path(__file__).resolve().parent
DEV_CASES = HERE / "dynamic_perfect_information_ceiling_v2" / "cases.pt"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    folder = args.directory
    protocol = json.loads((folder / "protocol.json").read_text())
    summary = json.loads((folder / "summary.json").read_text())
    exact_rows = [json.loads(line) for line in
                  (folder / "exact_rows.jsonl").read_text().splitlines()]
    online_rows = [json.loads(line) for line in
                   (folder / "online_rows.jsonl").read_text().splitlines()]
    bundle = torch.load(folder / "cases.pt", map_location="cpu",
                        weights_only=True)
    hashes = {
        name: sha(folder / filename) for name, filename in (
            ("cases", "cases.pt"), ("exact_rows", "exact_rows.jsonl"),
            ("online_rows", "online_rows.jsonl"),
            ("protocol", "protocol.json"))}
    if any(summary[f"{name}_sha256"] != value
           for name, value in hashes.items()):
        raise ValueError("run artifact hash mismatch")
    archived_sources = current_sources = True
    for relative, expected in protocol["source_sha256"].items():
        archived = folder / "source_snapshot" / relative
        current = ROOT / relative
        archived_sources &= archived.is_file() and sha(archived) == expected
        current_sources &= current.is_file() and sha(current) == expected
    if not archived_sources:
        raise ValueError("archived source mismatch")
    _, validation_ids = fingerprints(folder / "cases.pt")
    _, development_ids = fingerprints(DEV_CASES)
    if validation_ids & development_ids:
        raise ValueError("development instance reused")
    exact_map = {(row["instance"], row["cap"]): row
                 for row in exact_rows}
    if (len(exact_map) != 32 or len(online_rows) != 96
            or set(exact_map) != {(i, cap) for i in range(16)
                                  for cap in (1, 2)}):
        raise ValueError("missing exact or online rows")
    recomputed = audited_offline = 0
    for instance, sample in enumerate(bundle["data"]):
        releases, latest, reservation = release_protocol(sample, instance)
        adjusted = release_adjusted_sample(sample, releases, C)
        for cap in (1, 2):
            saved = exact_map[instance, cap]
            exact = certify_full_coverage_four_plus_four(
                sample, releases, C, PROFILE, cap, 5.0)
            if (exact["status"] != saved["status"]
                    or exact["completed"] != saved["completed"]
                    or exact["explored_search_nodes"]
                    != saved["explored_search_nodes"]
                    or exact["feasible_trip_routes"]
                    != saved["feasible_trip_routes"]):
                raise ValueError("certificate recomputation mismatch")
            if saved["status"] == "optimal_ceiling_certified":
                orders, _ = audit_offline(
                    adjusted, C, saved["routes"], saved["chains"],
                    cap, 5.0, 4)
                if orders != list(range(1, 9)):
                    raise ValueError("saved ceiling witness fails audit")
                audited_offline += 1
            recomputed += 1
    audited_online = 0
    for row in online_rows:
        sample = bundle["data"][row["instance"]]
        releases, latest, reservation = release_protocol(
            sample, row["instance"])
        deadlines = {order: min(latest[order], release + 45.0)
                     for order, release in releases.items()}
        engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        audit = audit_dynamic_log(
            engine, releases, row["log"], row["cap"], minimum_orders=4,
            turnaround=5.0, answer_deadlines=deadlines)
        expected_gap = (8 - row["completed"]
                        if row["perfect_information_status"]
                        == "optimal_ceiling_certified" else None)
        if (not audit["passed"] or audit != row["audit"]
                or len(audit["delivered"]) != row["completed"]
                or row["perfect_information_gap"] != expected_gap):
            raise ValueError("online trajectory mismatch")
        audited_online += 1
    certified = sum(row["status"] == "optimal_ceiling_certified"
                    for row in exact_rows)
    result = dict(
        status="verified", hashes_verified=True,
        archived_sources_verified=True,
        current_workspace_matches_run_sources=current_sources,
        development_instances_disjoint=True,
        exact_layers_recomputed=recomputed,
        certified_layers=certified,
        unresolved_layers=len(exact_rows) - certified,
        offline_witnesses_independently_audited=audited_offline,
        online_trajectories_reaudited=audited_online,
        cap2_all_16_certified=all(
            exact_map[i, 2]["status"] == "optimal_ceiling_certified"
            for i in range(16)),
        full_32_layer_analysis_authorized=certified == 32)
    (folder / "verification.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
