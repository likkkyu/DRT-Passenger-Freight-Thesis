"""Independent replay of the N=8 perfect-information ceiling certificates."""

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
    hashes = dict(
        cases=sha(folder / "cases.pt"),
        exact_rows=sha(folder / "exact_rows.jsonl"),
        online_rows=sha(folder / "online_rows.jsonl"),
        protocol=sha(folder / "protocol.json"))
    for name, value in hashes.items():
        if summary[f"{name}_sha256"] != value:
            raise ValueError(f"{name} hash mismatch")
    archived_sources = True
    current_sources = True
    for relative, expected in protocol["source_sha256"].items():
        archived = folder / "source_snapshot" / relative
        current = ROOT / relative
        archived_sources &= archived.is_file() and sha(archived) == expected
        current_sources &= current.is_file() and sha(current) == expected
    if not archived_sources:
        raise ValueError("source snapshot mismatch")
    if len(exact_rows) != 4 or len(online_rows) != 12:
        raise ValueError("incomplete saved experiment")

    exact_map = {(row["instance"], row["cap"]): row
                 for row in exact_rows}
    recomputed = 0
    offline_audits = 0
    for instance, sample in enumerate(bundle["data"]):
        releases, latest, reservation = release_protocol(sample, instance)
        adjusted = release_adjusted_sample(sample, releases, C)
        for cap in (1, 2):
            saved = exact_map[instance, cap]
            if (saved["releases"] != {str(k): v for k, v in releases.items()}
                    and saved["releases"] != releases):
                raise ValueError("saved release protocol mismatch")
            exact = certify_full_coverage_four_plus_four(
                sample, releases, C, PROFILE, cap, 5.0)
            if (exact["status"] != "optimal_ceiling_certified"
                    or exact["completed"] != 8
                    or exact["status"] != saved["status"]
                    or exact["orders"] != saved["orders"]):
                raise ValueError("ceiling recomputation mismatch")
            orders, _ = audit_offline(
                adjusted, C, saved["routes"], saved["chains"],
                cap, 5.0, 4)
            if orders != list(range(1, 9)):
                raise ValueError("saved ceiling chain fails independent audit")
            recomputed += 1
            offline_audits += 1

    online_audits = 0
    for row in online_rows:
        sample = bundle["data"][row["instance"]]
        releases, latest, reservation = release_protocol(
            sample, row["instance"])
        deadlines = {order: min(latest[order], release + 45.0)
                     for order, release in releases.items()}
        engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        audited = audit_dynamic_log(
            engine, releases, row["log"], row["cap"], minimum_orders=4,
            turnaround=5.0, answer_deadlines=deadlines)
        if (not audited["passed"] or audited != row["audit"]
                or len(audited["delivered"]) != row["completed"]
                or row["perfect_information_completed"] != 8
                or row["perfect_information_gap"] != 8 - row["completed"]):
            raise ValueError("online replay mismatch")
        online_audits += 1

    result = dict(
        status="verified", hashes_verified=True,
        archived_sources_verified=True,
        current_workspace_matches_run_sources=current_sources,
        exact_ceiling_problems_recomputed=recomputed,
        offline_chains_independently_audited=offline_audits,
        online_trajectories_reaudited=online_audits,
        all_four_layers_certified_at_absolute_upper_bound_8=True,
        all_online_gaps_recomputed=True)
    (folder / "verification.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
