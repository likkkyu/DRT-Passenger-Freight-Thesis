"""One-instance forward-only timing isolation for hard-four admission.

Diagnostic only: ``base_mask`` is not a candidate model and must never be used
as a paper result.  Separate processes are required because patches are
class-level and intentionally not uninstalled.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import signal
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / "experiments/evaluation_alignment_20261103/snapshot"
for folder in reversed(
    (
        ROOT / "experiments/dispatch_clock_fix_20261106",
        ROOT / "experiments/hard4_speed_20261106",
        SNAP / "experiments/reject_ablation_20261029",
        SNAP / "experiments/sensitivity_20261030",
        SNAP,
    )
):
    sys.path.insert(0, str(folder))

import torch  # noqa: E402
from torch.utils.data import default_collate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument(
        "--mode", choices=("canonical", "lazy_v4", "base_mask"), required=True
    )
    parser.add_argument("--seed", type=int, default=2026111501)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()

    output = Path(args.output).resolve()
    if output.exists():
        parser.error("Refusing to overwrite diagnostic output")
    checkpoint_path = Path(args.checkpoint).resolve()
    profile_path = SNAP / "outputs/normalization_profiles/normalization_n100.json"
    expected_profile_hash = "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316"
    if hashlib.sha256(profile_path.read_bytes()).hexdigest() != expected_profile_hash:
        raise ValueError("Normalization profile drift")

    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("Forward diagnostic timeout")),
    )
    signal.alarm(args.timeout)
    try:
        from clock_patch import install as install_clock
        from timing_candidate import install as install_timing
        from completion_guard import install as install_completion
        from depot_noop import install as install_depot_noop
        from run_v3 import install_policy

        install_clock()
        install_timing()
        install_completion()
        if args.mode == "canonical":
            from admission_targeted import install as install_admission

            install_admission()
        elif args.mode == "lazy_v4":
            from admission_lazy_v4 import install as install_admission

            install_admission()
        install_policy("learned")
        install_depot_noop()
        if args.mode == "lazy_v4":
            from lazy_decoder_v4 import install as install_decoder

            install_decoder()

        if args.mode == "lazy_v4":
            from admission_lazy_v4 import STATS as admission_stats, clear as clear_admission
        else:
            from admission_targeted import STATS as admission_stats, clear as clear_admission
        from evaluate_model import build_model_from_checkpoint
        from problem_mcvrptw_v2 import Config, MCVRPPDTWDataset

        profile = json.loads(profile_path.read_text())
        Config.set_normalization_profile(100, profile)
        sample = MCVRPPDTWDataset(num_samples=1, graph_size=100, seed=args.seed)[0]
        batch = default_collate([sample])
        device = torch.device("cuda:0")
        batch = {key: value.to(device) if hasattr(value, "to") else value for key, value in batch.items()}
        checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
        model = build_model_from_checkpoint(checkpoint, device)
        model.load_state_dict(checkpoint["model_state_dict"])
        model.eval()
        model.set_decode_type("greedy")
        clear_admission()
        torch.cuda.reset_peak_memory_stats(device)
        torch.cuda.synchronize(device)
        started = time.perf_counter()
        with torch.no_grad():
            objective, log_likelihood, actions_tensor = model(
                batch,
                return_pi=True,
                state_kwargs={
                    "max_concurrent_open_orders": 6,
                    "min_orders_per_dispatch": 4,
                    "enable_delivery_viability": True,
                    "enable_viability_fallback": False,
                    "relax_pickup_commitment_trip_time": False,
                },
            )
        torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - started
        actions = actions_tensor[0].detach().cpu().tolist()
        report = {
            "scope": "forward-only timing isolation; base_mask is not a scientifically valid candidate; lazy_v4 is a new policy requiring retraining",
            "mode": args.mode,
            "seed": args.seed,
            "checkpoint_sha256": hashlib.sha256(checkpoint_path.read_bytes()).hexdigest(),
            "normalization_profile_sha256": expected_profile_hash,
            "elapsed_seconds": elapsed,
            "peak_gpu_memory_mib": torch.cuda.max_memory_allocated(device) / 2**20,
            "objective": float(objective[0]),
            "log_likelihood": float(log_likelihood[0]),
            "finite": bool(torch.isfinite(objective).all() and torch.isfinite(log_likelihood).all()),
            "actions": len(actions),
            "completed_deliveries": sum(101 <= node <= 200 for node in actions),
            "explicit_rejections": sum(node == 201 for node in actions),
            "actions_sha256": hashlib.sha256(
                json.dumps(actions, separators=(",", ":")).encode()
            ).hexdigest(),
            "admission_stats": dict(admission_stats),
        }
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2), flush=True)
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    main()
