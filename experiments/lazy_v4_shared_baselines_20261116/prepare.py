"""Freeze a shared-instance insertion/LNS protocol after neural test closure."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
FORMAL_ROOT = (
    ROOT
    / "experiments/drl_canonical_audit_20261115/remote_evidence"
    / "lazy_transfer_formal_20261116/drl_lazy_v4_transfer_formal_20261116"
)
SEEDS = (314159, 271828, 161803)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    output = HERE / "formal_v3"
    output.mkdir(parents=True, exist_ok=False)
    final_reports = []
    for seed in SEEDS:
        path = FORMAL_ROOT / f"seed_{seed}/final_test/report.json"
        report = json.loads(path.read_text())
        if (
            report.get("status") != "passed"
            or report.get("dataset_seed") != 2026111901
            or report.get("samples") != 100
            or len(report.get("rows", [])) != 100
        ):
            raise ValueError(f"neural final report is not complete: {seed}")
        final_reports.append({"seed": seed, "path": str(path), "sha256": sha256(path)})

    source_paths = [
        HERE / "run.py",
        ROOT / "experiments/drl_canonical_audit_20261115/audit_common.py",
        ROOT / "experiments/drl_canonical_audit_20261115/evaluate_lazy_v4_canonical.py",
        ROOT / "experiments/drl_canonical_audit_20261115/admission_lazy_v4.py",
        ROOT / "experiments/drl_canonical_audit_20261115/lazy_decoder_v4.py",
        ROOT / "experiments/evaluation_alignment_20261103/snapshot/problem_mcvrptw_v2.py",
        ROOT / "experiments/dispatch_clock_fix_20261106/clock_patch.py",
        ROOT / "experiments/sensitivity_20261030/timing_candidate.py",
        ROOT / "experiments/sensitivity_20261030/completion_guard.py",
        ROOT / "experiments/reject_ablation_20261029/depot_noop.py",
        ROOT / "experiments/min_dispatch_hard_20261106/strict_insertion.py",
        ROOT / "experiments/mip_scip_20261106/insertion_start.py",
        ROOT / "experiments/hard4_lns_20261106/route_engine.py",
        ROOT / "experiments/hard4_lns_20261106/search.py",
    ]
    plan = {
        "status": "frozen_before_baseline_evaluation",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "scope": (
            "paired strict insertion and fixed-budget LNS on the exact 100 N100 "
            "instance identities used by the closed lazy-v4 neural final test"
        ),
        "timing_disclosure": (
            "protocol frozen after neural final-test closure but before any shared "
            "baseline outcome; all 100 instances retained"
        ),
        "supersedes": [
            (
                "formal_v1: preflight stopped at import before creating any route "
                "because the insertion_start dependency directory was absent from sys.path"
            ),
            (
                "formal_v2: first insertion plan passed route/scalar evaluation, but the "
                "unpatched tensor scorer differed; no baseline outcome was accepted"
            ),
        ],
        "graph_size": 100,
        "dataset_seed": 2026111901,
        "samples": 100,
        "methods": {
            "strict_insertion": {"deterministic": True},
            "strong_lns": {
                "initialization": "strict_insertion",
                "search_seed": 1234,
                "seconds_per_instance": 10.0,
                "max_iterations": 1000,
                "description": "bounded in-house LNS, not a published ALNS implementation",
            },
        },
        "hard_minimum_completed_orders_per_trip": 4,
        "max_concurrent_open_orders": 6,
        "cost_semantics_version": 4,
        "total_timeout_seconds": 7200,
        "stopping_rule": "all 100 instances or fail closed; no outcome-based exclusions",
        "statistics": (
            "paired N100 instance is the unit; compare seed-averaged neural output "
            "with one deterministic insertion and one fixed-seed LNS output"
        ),
        "neural_final_reports": final_reports,
        "source_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in source_paths},
    }
    (output / "PLAN.json").write_text(json.dumps(plan, indent=2) + "\n")
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()

