"""One-stage v4 fine-tuning launcher with explicit legacy-weight provenance."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import torch

import train_lazy_v4 as lazy
import train_canonical as base


EXPECTED_SOURCE_SHA256 = "c1d89b56a86815a9fd7ff0d027ce1b39b1677d1a60b28fb4fc42a1c4ffebea3e"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", required=True)
    parser.add_argument("--canonical-validation-seed", type=int, required=True)
    parser.add_argument("--canonical-normalization-profile", required=True)
    parser.add_argument("--transfer-checkpoint", required=True)
    args, training_args = parser.parse_known_args()
    if any(value.startswith("--resume") for value in training_args):
        parser.error("resume arguments are controlled by the transfer launcher")
    if any(value.startswith("--normalization-dir") for value in training_args):
        parser.error("normalization directory is controlled")

    profile_path = Path(args.canonical_normalization_profile).resolve()
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    if profile.get("graph_size") != 100:
        parser.error("transfer launcher is frozen to N100")
    checkpoint_path = Path(args.transfer_checkpoint).resolve()
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    provenance = checkpoint.get("weight_transfer_provenance", {})
    if provenance.get("source_checkpoint_sha256") != EXPECTED_SOURCE_SHA256:
        parser.error("unexpected legacy weight source")
    checkpoint_args = checkpoint.get("args", {})
    checkpoint_args = vars(checkpoint_args) if hasattr(checkpoint_args, "__dict__") else checkpoint_args
    for key, value in lazy.base.VERSIONS.items():
        if checkpoint_args.get(key) != value:
            parser.error(f"transfer runtime version mismatch: {key}")
    profile_sha = sha256(profile_path)
    if checkpoint.get("normalization_profile") != profile:
        parser.error("transfer checkpoint normalization profile mismatch")
    transfer_sha = sha256(checkpoint_path)
    training_args.extend(
        [
            "--normalization-dir", str(profile_path.parent),
            "--resume-path", str(checkpoint_path),
            "--resume-weights-only",
        ]
    )

    record = Path(args.record)
    record.mkdir(parents=True, exist_ok=False)
    source_files = {
        "launcher": Path(__file__).resolve(),
        "lazy_launcher": Path(lazy.__file__).resolve(),
        "lazy_decoder": lazy.HERE / "lazy_decoder_v4.py",
        "hard4_admission": lazy.HERE / "admission_lazy_v4.py",
        "canonical_base": Path(base.__file__).resolve(),
        "frozen_state": base.SNAP / "state_mcvrptw_v2.py",
        "frozen_problem": base.SNAP / "problem_mcvrptw_v2.py",
        "frozen_model": base.SNAP / "nets/attention_model.py",
        "frozen_trainer": base.SNAP / "run_training_optimized.py",
    }
    manifest = {
        "status": "running",
        "scope": "bounded v4 weight-transfer fine-tuning diagnostic; not a performance experiment",
        "started_unix": time.time(),
        "versions": lazy.base.VERSIONS,
        "canonical_validation_seed": args.canonical_validation_seed,
        "canonical_normalization_profile": profile,
        "canonical_normalization_profile_sha256": profile_sha,
        "transfer_runtime_checkpoint_sha256": transfer_sha,
        "transfer_source_checkpoint_sha256": EXPECTED_SOURCE_SHA256,
        "transfer_provenance": provenance,
        "training_args": training_args,
        "source_sha256": {key: sha256(path) for key, path in source_files.items()},
        "mutable_root_state_imported": False,
        "postdecode_underfilled_sanitizer_enabled": False,
    }
    manifest_path = record / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    try:
        lazy._install_stack()
        import run_training_optimized as training

        original_save = training.POMOTrainerOptimized._save_model
        validation_seed = int(args.canonical_validation_seed)
        training.POMOTrainerOptimized._validation_dataset_seed = lambda self: validation_seed

        def save_with_provenance(self, *save_args, **save_kwargs):
            for key, value in lazy.base.VERSIONS.items():
                setattr(self.args, key, value)
            self.args.canonical_validation_seed = validation_seed
            self.args.canonical_normalization_profile_sha256 = profile_sha
            self.args.depot_noop_fix = True
            self.args.postdecode_underfilled_sanitizer = False
            self.args.weight_transfer_only = True
            self.args.transfer_source_checkpoint_sha256 = EXPECTED_SOURCE_SHA256
            self.args.transfer_runtime_checkpoint_sha256 = transfer_sha
            return original_save(self, *save_args, **save_kwargs)

        training.POMOTrainerOptimized._save_model = save_with_provenance
        sys.argv = ["run_training_optimized.py", *training_args]
        training.main()
        manifest["status"] = "completed"
    except BaseException as exc:
        manifest.update(status="failed", error=repr(exc))
        raise
    finally:
        manifest["elapsed_seconds"] = time.time() - manifest["started_unix"]
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
