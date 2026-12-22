"""Independent audited evaluation for canonical-training checkpoints."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import signal
import time
import traceback
import importlib


ROOT = Path(__file__).resolve().parents[2]

from audit_common import (  # noqa: E402
    Config,
    install_deployment_patches,
    parameters,
    profile,
    verify_actions,
)
import torch  # noqa: E402
from torch.utils.data import default_collate  # noqa: E402


EXPECTED_VERSIONS = {
    "canonical_training_version": 1,
    "cost_semantics_version": 4,
    "dispatch_clock_version": 1,
    "completion_guard_version": 1,
    "hard4_admission_version": 3,
    "depot_noop_version": 1,
}
EXPECTED_NORMALIZATION_SHA256 = "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316"
ADMISSION_MODULE = "admission_targeted"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--graph-size", type=int, required=True)
    parser.add_argument("--samples", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    if args.graph_size not in (25, 50, 100, 200):
        parser.error("Unsupported graph size")
    if args.samples <= 0 or args.timeout <= 0:
        parser.error("Samples and timeout must be positive")

    checkpoint_path = Path(args.checkpoint).resolve()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = {
        "status": "running",
        "scope": "independent canonical-checkpoint audit; not model selection unless the caller predeclared this dataset",
        "checkpoint": str(checkpoint_path),
        "checkpoint_sha256": _sha256(checkpoint_path),
        "graph_size": args.graph_size,
        "samples": args.samples,
        "dataset_seed": args.seed,
        "device": args.device,
        "expected_versions": EXPECTED_VERSIONS,
        "rows": [],
    }

    def save() -> None:
        report["elapsed_seconds"] = time.monotonic() - started
        (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("Canonical evaluation timeout")),
    )
    signal.alarm(args.timeout)
    save()
    try:
        install_deployment_patches()
        admission = importlib.import_module(ADMISSION_MODULE)
        admission_stats, clear_admission = admission.STATS, admission.clear
        from completion_guard import STATS as guard_stats
        from evaluate_model import build_model_from_checkpoint
        from problem_mcvrptw_v2 import MCVRPPDTWDataset
        from run_v3 import install_policy

        checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
        checkpoint_args = checkpoint.get("args", {})
        checkpoint_args = vars(checkpoint_args) if hasattr(checkpoint_args, "__dict__") else checkpoint_args
        mismatches = {
            key: {"expected": value, "observed": checkpoint_args.get(key)}
            for key, value in EXPECTED_VERSIONS.items()
            if checkpoint_args.get(key) != value
        }
        if checkpoint_args.get("postdecode_underfilled_sanitizer") is not False:
            mismatches["postdecode_underfilled_sanitizer"] = {
                "expected": False,
                "observed": checkpoint_args.get("postdecode_underfilled_sanitizer"),
            }
        if checkpoint_args.get("canonical_normalization_profile_sha256") != EXPECTED_NORMALIZATION_SHA256:
            mismatches["canonical_normalization_profile_sha256"] = {
                "expected": EXPECTED_NORMALIZATION_SHA256,
                "observed": checkpoint_args.get("canonical_normalization_profile_sha256"),
            }
        if mismatches:
            raise ValueError({"checkpoint_semantic_mismatch": mismatches})

        normalization_profile = profile(args.graph_size)
        if _sha256(
            ROOT
            / "experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles"
            / f"normalization_n{args.graph_size}.json"
        ) != EXPECTED_NORMALIZATION_SHA256:
            raise ValueError("Frozen evaluation normalization profile drift")
        if checkpoint.get("normalization_profile") != normalization_profile:
            raise ValueError("Checkpoint normalization profile differs from frozen evaluation profile")
        Config.set_normalization_profile(args.graph_size, normalization_profile)
        config = parameters(Config)
        dataset = MCVRPPDTWDataset(
            num_samples=args.samples,
            graph_size=args.graph_size,
            seed=args.seed,
        )
        device = torch.device(args.device)
        install_policy("learned")
        model = build_model_from_checkpoint(checkpoint, device)
        model.load_state_dict(checkpoint["model_state_dict"])
        model.eval()
        model.set_decode_type("greedy")
        state_kwargs = {
            "max_concurrent_open_orders": 6,
            "min_orders_per_dispatch": 4,
            "enable_delivery_viability": True,
            "enable_viability_fallback": False,
            "relax_pickup_commitment_trip_time": False,
        }

        for instance, sample in enumerate(dataset):
            clear_admission()
            for key in guard_stats:
                guard_stats[key] = 0
            batch = default_collate([sample])
            batch = {key: value.to(device) if hasattr(value, "to") else value for key, value in batch.items()}
            if device.type == "cuda":
                torch.cuda.synchronize(device)
            inference_start = time.monotonic()
            with torch.no_grad():
                model_objective, log_likelihood, actions_tensor = model(
                    batch,
                    return_pi=True,
                    state_kwargs=state_kwargs,
                )
            if device.type == "cuda":
                torch.cuda.synchronize(device)
            inference_seconds = time.monotonic() - inference_start
            if not torch.isfinite(model_objective).all() or not torch.isfinite(log_likelihood).all():
                raise RuntimeError("Non-finite model output")
            actions = actions_tensor[0].detach().cpu().tolist()
            checked = verify_actions(sample, actions, args.graph_size, config, normalization_profile)
            objective_error = abs(float(model_objective[0]) - checked["cost"]["objective"])
            if objective_error > 0.02:
                raise RuntimeError(("Model/common objective mismatch", instance, objective_error))
            row = {
                "instance": instance,
                "actions": actions,
                "actions_sha256": hashlib.sha256(
                    json.dumps(actions, separators=(",", ":")).encode("utf-8")
                ).hexdigest(),
                "model_objective": float(model_objective[0]),
                "objective_error": objective_error,
                "inference_seconds": inference_seconds,
                "admission_stats": dict(admission_stats),
                "guard_stats": dict(guard_stats),
                **checked,
            }
            report["rows"].append(row)
            save()
            print(
                "AUDIT",
                instance + 1,
                "/",
                args.samples,
                "served",
                checked["audit"]["completed"],
                "J",
                round(checked["cost"]["objective"], 4),
                "seconds",
                round(inference_seconds, 3),
                flush=True,
            )

        report["summary"] = {
            "instances": len(report["rows"]),
            "mean_service_rate": sum(row["audit"]["completed"] for row in report["rows"])
            / (len(report["rows"]) * args.graph_size),
            "mean_objective": sum(row["cost"]["objective"] for row in report["rows"])
            / len(report["rows"]),
            "hard_violations": sum(len(row["audit"]["violations"]) for row in report["rows"]),
            "unfulfilled": sum(row["audit"]["unfulfilled"] for row in report["rows"]),
            "all_trips_at_least_four": all(
                all(completed >= 4 for completed in row["completed_per_trip"])
                for row in report["rows"]
            ),
            "all_objectives_finite": all(
                math.isfinite(row["cost"]["objective"]) for row in report["rows"]
            ),
            "max_model_common_objective_error": max(
                row["objective_error"] for row in report["rows"]
            ),
        }
        if (
            report["summary"]["hard_violations"]
            or report["summary"]["unfulfilled"]
            or not report["summary"]["all_trips_at_least_four"]
            or not report["summary"]["all_objectives_finite"]
        ):
            raise RuntimeError({"canonical_audit_failed": report["summary"]})
        report["status"] = "passed"
    except BaseException as exc:
        report.update(status="failed", error=repr(exc), traceback=traceback.format_exc())
        raise
    finally:
        save()
        signal.alarm(0)


if __name__ == "__main__":
    main()
