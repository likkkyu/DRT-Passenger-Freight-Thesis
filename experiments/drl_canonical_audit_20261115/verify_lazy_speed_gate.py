"""Fail-closed verdict for the bounded N100 lazy-certificate GPU gate."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import torch


EXPECTED_VERSIONS = {
    "canonical_training_version": 2,
    "cost_semantics_version": 4,
    "dispatch_clock_version": 1,
    "completion_guard_version": 1,
    "hard4_admission_version": 4,
    "lazy_certificate_decoder_version": 4,
    "depot_noop_version": 1,
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_root")
    args = parser.parse_args()
    root = Path(args.run_root).resolve()
    v3 = json.loads((root / "forward_v3.json").read_text())
    lazy = json.loads((root / "forward_lazy_v4.json").read_text())
    manifest = json.loads((root / "record/manifest.json").read_text())
    benchmark = json.loads((root / "benchmark.json").read_text())
    audit = json.loads((root / "audit/report.json").read_text())
    checkpoint = torch.load(
        root / "outputs/pomo_n100_optimized/model_best.pt",
        map_location="cpu",
        weights_only=False,
    )
    checkpoint_args = checkpoint.get("args", {})
    checkpoint_args = vars(checkpoint_args) if hasattr(checkpoint_args, "__dict__") else checkpoint_args
    failures = []
    if v3.get("checkpoint_sha256") != lazy.get("checkpoint_sha256"):
        failures.append("paired forwards used different checkpoint weights")
    if v3.get("seed") != lazy.get("seed"):
        failures.append("paired forwards used different scenario seed")
    if not v3.get("finite") or not lazy.get("finite"):
        failures.append("non-finite paired forward")
    speedup = float(v3.get("elapsed_seconds", math.inf)) / max(
        float(lazy.get("elapsed_seconds", 0.0)), 1e-12
    )
    if not math.isfinite(speedup) or speedup < 3.0:
        failures.append("N100 lazy forward speedup below predeclared 3x gate")
    if manifest.get("status") != "completed":
        failures.append("training manifest incomplete")
    for key, expected in EXPECTED_VERSIONS.items():
        if checkpoint_args.get(key) != expected:
            failures.append(f"checkpoint version mismatch: {key}")
    if checkpoint_args.get("amp_dtype") != "bf16" or checkpoint.get("amp_dtype") != "bf16":
        failures.append("BF16 precision record missing")
    optimizer_state = checkpoint.get("optimizer_state_dict", {}).get("state", {})
    steps = [float(value["step"]) for value in optimizer_state.values() if "step" in value]
    if not optimizer_state or not steps or min(steps) < 1:
        failures.append("no proven optimizer update")
    if not all(torch.isfinite(value).all().item() for value in checkpoint["model_state_dict"].values()):
        failures.append("non-finite checkpoint parameter")
    if benchmark.get("type") != "benchmark_final" or float(benchmark.get("avg_samples_per_s", 0)) <= 0:
        failures.append("training benchmark incomplete")
    summary = audit.get("summary", {})
    if audit.get("status") != "passed":
        failures.append("independent audit failed")
    if summary.get("instances") != 1 or summary.get("hard_violations") != 0 or summary.get("unfulfilled") != 0:
        failures.append("independent audit coverage or validity failure")
    if summary.get("all_trips_at_least_four") is not True:
        failures.append("hard-four trip audit failed")
    verdict = {
        "status": "passed" if not failures else "failed",
        "scope": "N100 speed/gradient/safety gate only; not model-quality evidence",
        "failures": failures,
        "paired_forward_speedup": speedup,
        "v3_forward_seconds": v3.get("elapsed_seconds"),
        "lazy_forward_seconds": lazy.get("elapsed_seconds"),
        "lazy_train_samples_per_s": benchmark.get("avg_samples_per_s"),
        "optimizer_state_entries": len(optimizer_state),
        "optimizer_step_min": min(steps) if steps else None,
        "audit_summary": summary,
    }
    (root / "LAZY_SPEED_GATE_VERDICT.json").write_text(json.dumps(verdict, indent=2))
    print(json.dumps(verdict, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
