"""Verify the post-hoc one-vehicle positive-witness run artifacts.

This verifier deliberately does not reinterpret a SCIP time limit as an
infeasibility certificate.  It audits any saved eight-order witness, while a
row without such a witness must remain ``unresolved``.
"""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from audit_joint import audit as audit_offline
from dynamic_perfect_information import release_adjusted_sample
from paired_fleet_study import C, ROOT
from run_dynamic_perfect_information_preflight import release_protocol


HERE = Path(__file__).resolve().parent
VALIDATION = HERE / "dynamic_perfect_information_validation_v1"
UNRESOLVED = (0, 5, 7, 8, 9, 10, 14, 15)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    folder = args.directory
    protocol = json.loads((folder / "protocol.json").read_text())
    summary = json.loads((folder / "summary.json").read_text())
    rows = [json.loads(line) for line in
            (folder / "rows.jsonl").read_text().splitlines()]

    hashes = {
        "cases": sha(folder / "cases.pt"),
        "rows": sha(folder / "rows.jsonl"),
        "protocol": sha(folder / "protocol.json"),
    }
    if any(summary[f"{key}_sha256"] != value
           for key, value in hashes.items()):
        raise ValueError("run artifact hash mismatch")
    if sha(folder / "cases.pt") != sha(VALIDATION / "cases.pt"):
        raise ValueError("validation case bundle changed")
    if (protocol["validation_cases_sha256"]
            != sha(VALIDATION / "cases.pt")):
        raise ValueError("protocol case hash mismatch")
    if (protocol["validation_exact_rows_sha256"]
            != sha(VALIDATION / "exact_rows.jsonl")):
        raise ValueError("validation exact-row hash mismatch")

    archived_sources = current_sources = True
    for relative, expected in protocol["source_sha256"].items():
        archived = folder / "source_snapshot" / relative
        current = ROOT / relative
        archived_sources &= archived.is_file() and sha(archived) == expected
        current_sources &= current.is_file() and sha(current) == expected
    if not archived_sources:
        raise ValueError("archived source mismatch")

    if (tuple(row["instance"] for row in rows) != UNRESOLVED
            or tuple(protocol["unresolved_instances"]) != UNRESOLVED):
        raise ValueError("frozen unresolved set or order changed")
    original_rows = [json.loads(line) for line in
                     (VALIDATION / "exact_rows.jsonl").read_text().splitlines()]
    original_unresolved = tuple(sorted(
        row["instance"] for row in original_rows
        if row["cap"] == 1 and row["status"] == "unresolved"))
    if original_unresolved != UNRESOLVED:
        raise ValueError("original unresolved set mismatch")

    bundle = torch.load(folder / "cases.pt", map_location="cpu",
                        weights_only=True)
    audited_witnesses = 0
    for row in rows:
        sample = bundle["data"][row["instance"]]
        releases, _, reservation = release_protocol(sample, row["instance"])
        if ({int(key): value for key, value in row["releases"].items()}
                != releases or row["reservation_orders"] != reservation):
            raise ValueError("release protocol mismatch")
        positive = (row["solver_completed"] == 8
                    and "routes" in row and "chains" in row)
        expected_status = ("optimal_ceiling_certified" if positive
                           else "unresolved")
        if row["status"] != expected_status:
            raise ValueError("positive-witness status mismatch")
        if positive:
            adjusted = release_adjusted_sample(sample, releases, C)
            orders, _ = audit_offline(
                adjusted, C, row["routes"], row["chains"], 1, 5.0, 4)
            if orders != list(range(1, 9)):
                raise ValueError("saved witness fails independent audit")
            audited_witnesses += 1

    certified = sum(row["status"] == "optimal_ceiling_certified"
                    for row in rows)
    result = dict(
        status="verified", hashes_verified=True,
        validation_inputs_verified=True,
        archived_sources_verified=True,
        current_workspace_matches_run_sources=current_sources,
        frozen_unresolved_set_verified=True,
        attempted_rows=len(rows), certified_rows=certified,
        unresolved_rows=len(rows) - certified,
        positive_witnesses_independently_audited=audited_witnesses,
        no_timeout_interpreted_as_infeasible=all(
            row["status"] == "unresolved"
            for row in rows if row["solver_status"] == "timelimit"),
        preregistered_validation_recovered=False,
    )
    (folder / "verification.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
