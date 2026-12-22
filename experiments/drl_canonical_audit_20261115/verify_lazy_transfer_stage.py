"""Verify the bounded lazy-v4 legacy-weight fine-tuning diagnostic."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import torch


SOURCE_SHA = "c1d89b56a86815a9fd7ff0d027ce1b39b1677d1a60b28fb4fc42a1c4ffebea3e"
PROFILE_SHA = "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_root")
    args = parser.parse_args()
    root = Path(args.run_root).resolve()
    manifest = json.loads((root / "record/manifest.json").read_text())
    log = json.loads((root / "outputs/pomo_n100_optimized/training_log.json").read_text())
    audit = json.loads((root / "audit/report.json").read_text())
    benchmark = json.loads((root / "benchmark.json").read_text())
    checkpoint = torch.load(
        root / "outputs/pomo_n100_optimized/model_best.pt", map_location="cpu", weights_only=False
    )
    cp_args = checkpoint["args"]
    cp_args = vars(cp_args) if hasattr(cp_args, "__dict__") else cp_args
    expected = {
        "graph_size": 100, "batch_size": 4, "n_epochs": 1, "epoch_size": 256,
        "val_size": 64, "pomo_size": 1, "lr": 1e-5, "amp": True,
        "amp_dtype": "bf16", "seed": 1234, "canonical_validation_seed": 2026111501,
        "canonical_training_version": 2, "cost_semantics_version": 4,
        "dispatch_clock_version": 1, "completion_guard_version": 1,
        "hard4_admission_version": 4, "lazy_certificate_decoder_version": 4,
        "depot_noop_version": 1, "postdecode_underfilled_sanitizer": False,
        "canonical_normalization_profile_sha256": PROFILE_SHA,
        "weight_transfer_only": True, "transfer_source_checkpoint_sha256": SOURCE_SHA,
    }
    failures = []
    if manifest.get("status") != "completed": failures.append("training manifest incomplete")
    if manifest.get("transfer_source_checkpoint_sha256") != SOURCE_SHA: failures.append("source provenance drift")
    for key, value in expected.items():
        if cp_args.get(key) != value: failures.append(f"checkpoint argument drift: {key}")
    if checkpoint.get("checkpoint_role") != "best" or checkpoint.get("selection_rule") != "business_first":
        failures.append("business-first checkpoint selection drift")
    if len(log.get("train", [])) != 1 or len(log.get("val", [])) != 1:
        failures.append("expected exactly one train/validation epoch")
    numbers = [float(v) for row in log.get("train", []) + log.get("val", []) for v in row.values() if isinstance(v, (int, float))]
    if not numbers or not all(math.isfinite(v) for v in numbers): failures.append("non-finite training scalar")
    state = checkpoint.get("optimizer_state_dict", {}).get("state", {})
    steps = [float(v["step"]) for v in state.values() if isinstance(v, dict) and "step" in v]
    if len(state) != 89 or not steps or min(steps) != 64.0 or max(steps) != 64.0:
        failures.append("optimizer update count mismatch")
    if not all(torch.isfinite(v).all().item() for v in checkpoint["model_state_dict"].values()):
        failures.append("non-finite checkpoint parameter")
    summary = audit.get("summary", {})
    if audit.get("status") != "passed" or summary.get("instances") != 64:
        failures.append("independent audit incomplete")
    if summary.get("hard_violations") != 0 or summary.get("unfulfilled") != 0:
        failures.append("independent audit found violation/residual")
    if summary.get("all_trips_at_least_four") is not True:
        failures.append("hard-four requirement failed")
    if benchmark.get("type") != "benchmark_final" or benchmark.get("measured_epochs") != 1:
        failures.append("benchmark incomplete")
    verdict = {
        "status": "passed" if not failures else "failed",
        "scope": "bounded weight-transfer fine-tuning safety/quality diagnostic",
        "failures": failures,
        "source_reference_service_rate": 0.91625,
        "from_scratch_stage_a_service_rate": 0.88265625,
        "validation": log.get("val", [None])[-1],
        "audit_summary": summary,
        "optimizer_state_entries": len(state),
        "optimizer_step_range": [min(steps), max(steps)] if steps else None,
    }
    (root / "TRANSFER_STAGE_VERDICT.json").write_text(json.dumps(verdict, indent=2))
    print(json.dumps(verdict, indent=2))
    if failures: raise SystemExit(1)


if __name__ == "__main__":
    main()
