"""Evaluate the predeclared Stage-A safety and timing gate."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import torch


EXPECTED_NORMALIZATION_SHA256 = "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316"
EXPECTED_CHECKPOINT_ARGS = {
    "graph_size": 100,
    "batch_size": 4,
    "n_epochs": 2,
    "epoch_size": 256,
    "val_size": 64,
    "pomo_size": 1,
    "embedding_dim": 256,
    "hidden_dim": 256,
    "n_encode_layers": 6,
    "n_heads": 8,
    "lr": 0.00003,
    "checkpoint_encoder": True,
    "amp": True,
    "amp_dtype": "bf16",
    "reject_warmup_epochs": 0,
    "enable_rideshare_curriculum": False,
    "max_concurrent_open_orders": 6,
    "min_orders_per_dispatch": 4,
    "enable_delivery_viability": True,
    "enable_viability_fallback": False,
    "relax_pickup_commitment_trip_time": False,
    "seed": 1234,
    "canonical_validation_seed": 2026111501,
    "postdecode_underfilled_sanitizer": False,
    "canonical_normalization_profile_sha256": EXPECTED_NORMALIZATION_SHA256,
}


def _peak_gpu_memory_mib(path: Path) -> float | None:
    if not path.exists():
        return None
    peak = None
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            raw = row.get(" memory.used [MiB]") or row.get("memory.used [MiB]")
            if raw is None:
                continue
            value = float(raw.replace("MiB", "").strip())
            peak = value if peak is None else max(peak, value)
    return peak


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_root")
    args = parser.parse_args()
    root = Path(args.run_root).resolve()
    manifest = json.loads((root / "record/manifest.json").read_text())
    log = json.loads((root / "outputs/pomo_n100_optimized/training_log.json").read_text())
    audit = json.loads((root / "audit/report.json").read_text())
    benchmark_path = root / "benchmark.json"
    benchmark = json.loads(benchmark_path.read_text()) if benchmark_path.exists() else None
    environment_path = root / "environment.json"
    environment = json.loads(environment_path.read_text()) if environment_path.exists() else None
    checkpoint = torch.load(
        root / "outputs/pomo_n100_optimized/model_best.pt",
        map_location="cpu",
        weights_only=False,
    )
    checkpoint_args = checkpoint.get("args", {})
    checkpoint_args = (
        vars(checkpoint_args) if hasattr(checkpoint_args, "__dict__") else checkpoint_args
    )
    expected_profile = json.loads(
        (
            Path(__file__).resolve().parents[2]
            / "experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n100.json"
        ).read_text()
    )
    peak_gpu_memory_mib = _peak_gpu_memory_mib(root / "gpu_monitor.csv")

    failures = []
    if manifest.get("status") != "completed":
        failures.append("training manifest did not complete")
    if manifest.get("canonical_validation_seed") != 2026111501:
        failures.append("validation seed drift")
    if manifest.get("postdecode_underfilled_sanitizer_enabled") is not False:
        failures.append("post-decode sanitizer enabled")
    if manifest.get("canonical_normalization_profile_sha256") != EXPECTED_NORMALIZATION_SHA256:
        failures.append("training manifest normalization hash drift")
    if manifest.get("canonical_normalization_profile") != expected_profile:
        failures.append("training manifest normalization values drift")
    if log.get("normalization_profile") != expected_profile:
        failures.append("training log normalization values drift")
    if checkpoint.get("normalization_profile") != expected_profile:
        failures.append("checkpoint normalization values drift")
    for key, expected in EXPECTED_CHECKPOINT_ARGS.items():
        observed = checkpoint_args.get(key)
        if observed != expected:
            failures.append(
                f"checkpoint argument drift: {key} expected={expected!r} observed={observed!r}"
            )
    if checkpoint.get("checkpoint_role") != "best":
        failures.append("audited checkpoint is not the business-first best checkpoint")
    if checkpoint.get("selection_rule") != "business_first":
        failures.append("checkpoint selection rule drift")
    if checkpoint.get("business_clean") is not True:
        failures.append("business-first checkpoint was not validation-clean")
    optimizer_state = checkpoint.get("optimizer_state_dict", {}).get("state", {})
    optimizer_steps = [
        float(value["step"])
        for value in optimizer_state.values()
        if isinstance(value, dict) and "step" in value
    ]
    if not optimizer_state or not optimizer_steps or min(optimizer_steps) < 1.0:
        failures.append("checkpoint does not prove a completed optimizer update")
    if not all(torch.isfinite(value).all().item() for value in checkpoint["model_state_dict"].values()):
        failures.append("checkpoint contains non-finite model parameters")
    if len(log.get("train", [])) != 2 or len(log.get("val", [])) != 2:
        failures.append("expected two complete train/validation epochs")
    numeric_values = []
    for row in log.get("train", []) + log.get("val", []):
        numeric_values.extend(float(value) for value in row.values() if isinstance(value, (int, float)))
    if not numeric_values or not all(math.isfinite(value) for value in numeric_values):
        failures.append("non-finite training/validation scalar")
    for row in log.get("val", []):
        for key in (
            "avg_unfulfilled_orders",
            "avg_pickup_only_orders",
            "avg_started_not_completed_orders",
            "avg_untouched_unrejected_orders",
        ):
            if abs(float(row.get(key, math.inf))) > 1e-9:
                failures.append(f"validation residual: {key}")
    summary = audit.get("summary", {})
    if audit.get("status") != "passed":
        failures.append("independent audit did not pass")
    if summary.get("instances") != 64:
        failures.append("independent audit did not cover 64 instances")
    if summary.get("hard_violations") != 0 or summary.get("unfulfilled") != 0:
        failures.append("independent audit found violations or residuals")
    if summary.get("all_trips_at_least_four") is not True:
        failures.append("hard-four trip requirement failed")
    if summary.get("all_objectives_finite") is not True:
        failures.append("non-finite audited objective")
    if float(summary.get("max_model_common_objective_error", math.inf)) > 0.02:
        failures.append("model/common objective mismatch")
    if benchmark is None:
        failures.append("benchmark output missing")
    elif (
        benchmark.get("type") != "benchmark_final"
        or int(benchmark.get("measured_epochs", 0)) < 1
        or float(benchmark.get("avg_samples_per_s", 0.0)) <= 0.0
    ):
        failures.append("benchmark output is incomplete or non-positive")
    if peak_gpu_memory_mib is None or not math.isfinite(peak_gpu_memory_mib):
        failures.append("GPU memory monitoring output missing or invalid")
    if environment is None:
        failures.append("environment preflight record missing")
    elif environment.get("torch_cuda") is None or float(environment.get("gpu_memory_gib", 0)) < 30:
        failures.append("CUDA runtime missing or GPU memory below the predeclared 32-GiB class")

    verdict = {
        "status": "passed" if not failures else "failed",
        "scope": "Stage-A timing and safety gate only; no performance conclusion",
        "failures": sorted(set(failures)),
        "training_elapsed_seconds": manifest.get("elapsed_seconds"),
        "audit_elapsed_seconds": audit.get("elapsed_seconds"),
        "audit_summary": summary,
        "benchmark_available": benchmark is not None,
        "benchmark_avg_samples_per_s": (
            benchmark.get("avg_samples_per_s") if benchmark is not None else None
        ),
        "peak_gpu_memory_mib": peak_gpu_memory_mib,
        "checkpoint_sha256": audit.get("checkpoint_sha256"),
        "optimizer_state_entries": len(optimizer_state),
        "optimizer_step_min": min(optimizer_steps) if optimizer_steps else None,
        "optimizer_step_max": max(optimizer_steps) if optimizer_steps else None,
        "environment": environment,
    }
    (root / "STAGE_A_VERDICT.json").write_text(json.dumps(verdict, indent=2))
    print(json.dumps(verdict, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
