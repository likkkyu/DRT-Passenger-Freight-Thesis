"""Re-audit the saved dynamic pilot without using simulator state."""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from audit_dynamic_events import audit_dynamic_log
from paired_fleet_study import C, PROFILE, ROOT
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints


HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    folder = args.directory
    protocol = json.loads((folder / "protocol.json").read_text())
    summary = json.loads((folder / "summary.json").read_text())
    for filename, key in (("cases.pt", "scenario_sha256"),
                          ("protocol.json", "protocol_sha256"),
                          ("rows.jsonl", "rows_sha256")):
        if sha(folder / filename) != summary[key]:
            raise ValueError(f"artifact hash mismatch: {filename}")
    common_cases_sha256 = protocol.get("common_cases_sha256")
    if common_cases_sha256 is not None:
        if sha(folder / "cases.pt") != common_cases_sha256:
            raise ValueError("saved cases differ from declared common input")
        if not protocol.get("shared_case_archives"):
            raise ValueError("common input lacks a shared-case provenance path")
    archived_source_verified = False
    current_source_matches = {}
    snapshots = protocol.get("source_snapshot")
    for filename, expected in protocol["source_sha256"].items():
        current_source_matches[filename] = (
            (ROOT / filename).is_file() and sha(ROOT / filename) == expected)
        if snapshots is None:
            if not current_source_matches[filename]:
                raise ValueError(f"source hash mismatch: {filename}")
            continue
        snapshot = Path(snapshots[filename])
        if snapshot.is_absolute() or ".." in snapshot.parts:
            raise ValueError(f"unsafe source snapshot path: {snapshot}")
        if sha(folder / snapshot) != expected:
            raise ValueError(f"archived source hash mismatch: {filename}")
    if snapshots is not None:
        if set(snapshots) != set(protocol["source_sha256"]):
            raise ValueError("source snapshot manifest mismatch")
        archived_source_verified = True

    samples = torch.load(folder / "cases.pt", map_location="cpu",
                         weights_only=True)["data"]
    rows = [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()]
    admissions = protocol.get("admissions", ["immediate"])
    expected = {(instance, share, cap, window, policy, admission)
                for instance in range(protocol["cases"])
                for share in protocol["dynamic_shares"]
                for cap in protocol["caps"]
                for window in protocol["answer_windows"]
                for policy in protocol["policies"]
                for admission in admissions}
    actual = {(row["instance"], row["dynamic_share"], row["cap"],
               row["answer_window"], row["policy"],
               row.get("admission", "immediate"))
              for row in rows}
    if actual != expected or len(actual) != len(rows):
        raise ValueError("missing or duplicate pilot arm")

    for row in rows:
        sample = samples[row["instance"]]
        releases = {int(key): value for key, value in row["releases"].items()}
        deadlines = {int(key): value for key, value in row["answer_deadlines"].items()}
        engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        audited = audit_dynamic_log(
            engine, releases, row["log"], row["cap"], minimum_orders=4,
            turnaround=protocol["turnaround_minutes"],
            answer_deadlines=deadlines)
        passenger = sum(int(sample["node_type"][order - 1]) == 1
                        for order in audited["delivered"])
        if (len(audited["delivered"]) != row["completed"]
                or passenger != row["passenger_completed"]
                or len(audited["delivered"]) - passenger != row["cargo_completed"]
                or len(audited["rejected"]) != row["rejected"]):
            raise ValueError("saved metrics differ from event audit")

    _, current = fingerprints(folder / "cases.pt")
    archived_paths = protocol.get("instance_reuse_archives")
    if archived_paths is None:
        archived_paths = [
            "thesis_research_20261107/threshold_confirmation_v1/cases.pt",
            "thesis_research_20261107/threshold_pilot_v2/cases.pt",
            "thesis_research_20261107/paired_confirmation_v1/cases.pt",
            "thesis_research_20261107/paired_pilot_v1/cases.pt",
            "experiments/hard4_confirmation_20261106/confirmation_v1/common_n50_seed9416377.pt",
            "experiments/neural_confirmation_20261107/confirmation_v1/common_n50_seed20711369.pt",
        ]
    archives = [ROOT / path for path in archived_paths]
    disjoint = {str(path.relative_to(ROOT)): not bool(current & fingerprints(path)[1])
                for path in archives}
    if not all(disjoint.values()):
        raise ValueError("pilot reused an archived instance")
    print(json.dumps(dict(
        passed=True, audited_rows=len(rows), expected_rows=len(expected),
        archived_source_verified=archived_source_verified,
        current_source_matches=current_source_matches,
        no_exact_instances_reused=disjoint,
        scenario_sha256=summary["scenario_sha256"],
        rows_sha256=summary["rows_sha256"]), indent=2))


if __name__ == "__main__":
    main()
