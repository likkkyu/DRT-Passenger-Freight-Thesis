"""Isolated canonical-training entry for bounded local smoke tests.

This launcher intentionally imports the frozen 2026-11-03 source snapshot and
then installs exactly the deployment patches used by the formal comparison.
It does not import the mutable repository-root State/Problem implementations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / "experiments/evaluation_alignment_20261103/snapshot"
PATCH_ROOTS = (
    ROOT / "experiments/hard4_confirmation_20261106",
    ROOT / "experiments/dispatch_clock_fix_20261106",
    ROOT / "experiments/hard4_speed_20261106",
    SNAP / "experiments/reject_ablation_20261029",
    SNAP / "experiments/sensitivity_20261030",
    SNAP,
)
for folder in reversed(PATCH_ROOTS):
    sys.path.insert(0, str(folder))


VERSIONS = {
    "canonical_training_version": 1,
    "cost_semantics_version": 4,
    "dispatch_clock_version": 1,
    "completion_guard_version": 1,
    "hard4_admission_version": 3,
    "depot_noop_version": 1,
}
HARD4_SOURCE = ROOT / "experiments/hard4_speed_20261106/admission_targeted.py"
LAUNCHER_SOURCE = Path(__file__).resolve()
EXTRA_SOURCE_FILES = {}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _install_stack() -> None:
    from clock_patch import install as install_clock
    from timing_candidate import install as install_timing
    from completion_guard import install as install_completion
    from admission_targeted import install as install_admission
    from run_v3 import install_policy
    from depot_noop import install as install_depot_noop

    install_clock()
    install_timing()
    install_completion()
    install_admission()
    install_policy("learned")
    install_depot_noop()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", required=True)
    parser.add_argument("--canonical-validation-seed", type=int, required=True)
    parser.add_argument("--canonical-normalization-profile", required=True)
    args, training_args = parser.parse_known_args()
    if any(value.startswith("--resume") for value in training_args):
        parser.error("Canonical smoke must start from scratch")
    if any(value.startswith("--normalization-dir") for value in training_args):
        parser.error("Normalization directory is controlled by the canonical profile")

    normalization_path = Path(args.canonical_normalization_profile).resolve()
    normalization_profile = json.loads(normalization_path.read_text(encoding="utf-8"))
    if normalization_profile.get("graph_size") != 100:
        parser.error("This frozen launcher requires the N100 normalization profile")
    for key in (
        "energy_cost_raw",
        "passenger_delivery_delay_cost_raw",
        "cargo_delay_cost_raw",
        "vehicle_cost_norm",
    ):
        if float(normalization_profile.get(key, 0.0)) <= 0.0:
            parser.error(f"Invalid canonical normalization field: {key}")
    normalization_sha256 = _sha256(normalization_path)
    training_args.extend(["--normalization-dir", str(normalization_path.parent)])

    record = Path(args.record)
    record.mkdir(parents=True, exist_ok=False)
    source_files = {
        "state": SNAP / "state_mcvrptw_v2.py",
        "problem": SNAP / "problem_mcvrptw_v2.py",
        "model": SNAP / "nets/attention_model.py",
        "trainer": SNAP / "run_training_optimized.py",
        "clock": ROOT / "experiments/dispatch_clock_fix_20261106/clock_patch.py",
        "cost": SNAP / "experiments/sensitivity_20261030/timing_candidate.py",
        "completion": SNAP / "experiments/sensitivity_20261030/completion_guard.py",
        "hard4": HARD4_SOURCE,
        "depot_noop": SNAP / "experiments/reject_ablation_20261029/depot_noop.py",
        "normalization_profile": normalization_path,
        "launcher": LAUNCHER_SOURCE,
        **EXTRA_SOURCE_FILES,
    }
    manifest = {
        "status": "running",
        "scope": "bounded canonical training smoke; not a performance experiment",
        "started_unix": time.time(),
        "versions": VERSIONS,
        "canonical_validation_seed": args.canonical_validation_seed,
        "canonical_normalization_profile": normalization_profile,
        "canonical_normalization_profile_sha256": normalization_sha256,
        "training_args": training_args,
        "source_sha256": {name: _sha256(path) for name, path in source_files.items()},
        "mutable_root_state_imported": False,
        "postdecode_underfilled_sanitizer_enabled": False,
    }
    manifest_path = record / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    try:
        _install_stack()
        import run_training_optimized as training

        original_save = training.POMOTrainerOptimized._save_model
        validation_seed = int(args.canonical_validation_seed)

        def fixed_validation_seed(self):
            return validation_seed

        training.POMOTrainerOptimized._validation_dataset_seed = fixed_validation_seed

        def save_with_versions(self, *save_args, **save_kwargs):
            for key, value in VERSIONS.items():
                setattr(self.args, key, value)
            self.args.canonical_validation_seed = validation_seed
            self.args.canonical_normalization_profile_sha256 = normalization_sha256
            self.args.depot_noop_fix = True
            self.args.postdecode_underfilled_sanitizer = False
            return original_save(self, *save_args, **save_kwargs)

        training.POMOTrainerOptimized._save_model = save_with_versions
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
