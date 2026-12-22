"""Fail-closed verifier for one predeclared formal fine-tuning seed."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import torch


SOURCE_SHA = "c1d89b56a86815a9fd7ff0d027ce1b39b1677d1a60b28fb4fc42a1c4ffebea3e"
PROFILE_SHA = "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316"
ALLOWED_SEEDS = {314159, 271828, 161803}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_root")
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    if args.seed not in ALLOWED_SEEDS:
        parser.error("seed is not in the frozen formal protocol")
    root = Path(args.run_root).resolve()
    manifest = json.loads((root / "record/manifest.json").read_text())
    log = json.loads((root / "outputs/pomo_n100_optimized/training_log.json").read_text())
    audit = json.loads((root / "validation_audit/report.json").read_text())
    checkpoint_path = root / "outputs/pomo_n100_optimized/model_best.pt"
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    cp_args = checkpoint["args"]
    cp_args = vars(cp_args) if hasattr(cp_args, "__dict__") else cp_args
    expected = {
        "graph_size": 100, "batch_size": 4, "n_epochs": 1, "epoch_size": 256,
        "val_size": 64, "pomo_size": 1, "lr": 1e-5, "amp": True,
        "amp_dtype": "bf16", "checkpoint_encoder": True, "seed": args.seed,
        "canonical_validation_seed": 2026111501, "reject_warmup_epochs": 0,
        "enable_rideshare_curriculum": False, "max_concurrent_open_orders": 6,
        "min_orders_per_dispatch": 4, "enable_delivery_viability": True,
        "enable_viability_fallback": False, "relax_pickup_commitment_trip_time": False,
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
        failures.append("checkpoint selection drift")
    if checkpoint.get("business_clean") is not True: failures.append("validation is not business-clean")
    if len(log.get("train", [])) != 1 or len(log.get("val", [])) != 1:
        failures.append("expected one complete epoch")
    numbers = [float(v) for row in log.get("train", []) + log.get("val", []) for v in row.values() if isinstance(v, (int, float))]
    if not numbers or not all(math.isfinite(v) for v in numbers): failures.append("non-finite training scalar")
    state = checkpoint.get("optimizer_state_dict", {}).get("state", {})
    steps = [float(v["step"]) for v in state.values() if isinstance(v, dict) and "step" in v]
    if len(state) != 89 or not steps or min(steps) != 64.0 or max(steps) != 64.0:
        failures.append("optimizer update count mismatch")
    if not all(torch.isfinite(v).all().item() for v in checkpoint["model_state_dict"].values()):
        failures.append("non-finite checkpoint parameter")
    summary = audit.get("summary", {})
    if audit.get("status") != "passed" or audit.get("dataset_seed") != 2026111501 or summary.get("instances") != 64:
        failures.append("validation audit protocol mismatch")
    if audit.get("checkpoint_sha256") != hashlib.sha256(checkpoint_path.read_bytes()).hexdigest():
        failures.append("validation audit checkpoint hash mismatch")
    if summary.get("hard_violations") != 0 or summary.get("unfulfilled") != 0:
        failures.append("validation audit violation/residual")
    if summary.get("all_trips_at_least_four") is not True:
        failures.append("hard-four validation failure")
    if summary.get("all_objectives_finite") is not True or float(summary.get("max_model_common_objective_error", math.inf)) > 0.02:
        failures.append("validation objective audit failure")
    verdict = {
        "status": "passed" if not failures else "failed",
        "seed": args.seed,
        "failures": failures,
        "checkpoint": str(checkpoint_path),
        "validation_summary": summary,
        "optimizer_state_entries": len(state),
        "optimizer_step_range": [min(steps), max(steps)] if steps else None,
    }
    (root / "FORMAL_SEED_VERDICT.json").write_text(json.dumps(verdict, indent=2))
    print(json.dumps(verdict, indent=2))
    if failures: raise SystemExit(1)


if __name__ == "__main__":
    main()
