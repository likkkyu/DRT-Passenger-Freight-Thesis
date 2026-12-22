"""Post-run evidence check for the paired fleet study."""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from audit_joint import ROOT, audit


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprints(path):
    samples = torch.load(path, weights_only=True, map_location="cpu")["data"]
    signatures = set()
    for sample in samples:
        h = hashlib.sha256()
        fields = ("depot", "loc", "node_type", "time_windows", "demand_passenger", "demand_cargo")
        for field in fields:
            tensor = sample[field]
            h.update(field.encode())
            h.update(str(tuple(tensor.shape)).encode())
            h.update(str(tensor.dtype).encode())
            h.update(tensor.contiguous().numpy().tobytes())
        signatures.add(h.hexdigest())
    if len(signatures) != len(samples):
        raise ValueError(f"Duplicate instances in {path}")
    return samples, signatures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    p = args.directory
    plan = json.loads((p / "protocol.json").read_text())
    summary = json.loads((p / "summary.json").read_text())
    if summary["status"] != "completed":
        raise ValueError("Study not completed")
    for name, key in (("cases.pt", "scenario_sha256"), ("rows.jsonl", "rows_sha256"), ("protocol.json", "protocol_sha256")):
        if sha(p / name) != summary[key]:
            raise ValueError(f"Artifact hash mismatch: {name}")
    for name, expected in plan["source_sha256"].items():
        if sha(ROOT / name) != expected:
            raise ValueError(f"Source hash mismatch: {name}")

    data, current = fingerprints(p / "cases.pt")
    historical = [
        ROOT / "experiments/hard4_confirmation_20261106/confirmation_v1/common_n50_seed9416377.pt",
        ROOT / "experiments/neural_confirmation_20261107/confirmation_v1/common_n50_seed20711369.pt",
        p.parent / "paired_pilot_v1/cases.pt",
    ]
    disjoint = {path.name: not bool(current & fingerprints(path)[1]) for path in historical}
    if not all(disjoint.values()):
        raise ValueError("At least one test instance reused historical data")
    rows = [json.loads(line) for line in (p / "rows.jsonl").read_text().splitlines()]
    expected_keys = {(i, f) for i in range(plan["cases"]) for f in plan["caps"]}
    if len(data) != plan["cases"] or len(rows) != len(expected_keys) or {(r["instance"], r["cap"]) for r in rows} != expected_keys:
        raise ValueError("Missing or duplicate study record")
    for row in rows:
        i, cap = row["instance"], row["cap"]
        for arm in ("initial", "deferred", "joint"):
            v = row[arm]
            completed, lateness = audit(data[i], plan["physical_config"], v["routes"], v["chains"],
                                        cap, plan["turnaround"], plan["minimum_orders"])
            passengers = sum(int(data[i]["node_type"][order - 1]) == 1 for order in completed)
            if (len(completed) != v["completed"] or passengers != v["passenger_completed"]
                    or len(completed) - passengers != v["cargo_completed"]
                    or sorted(set(range(1, plan["n"] + 1)) - set(completed)) != v["declined"]
                    or len(v["routes"]) != v["trips"] or len(v["chains"]) != v["vehicles"]
                    or any(abs(a - b) > 1e-7 for a, b in zip(lateness, v["passenger_cargo_lateness_minutes"]))):
                raise ValueError((i, cap, arm, "Inconsistent saved metrics"))
    print(json.dumps(dict(scenario_sha256=summary["scenario_sha256"], rows_sha256=summary["rows_sha256"],
                          no_exact_instances_reused=disjoint, audited_plans=3 * len(rows), passed=True), indent=2))


if __name__ == "__main__":
    main()
