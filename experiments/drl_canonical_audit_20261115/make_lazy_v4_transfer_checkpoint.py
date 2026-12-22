"""Wrap legacy network weights for an explicitly labelled v4 runtime audit.

This does not claim that the source checkpoint was trained under v4.  It makes
the distinction machine-readable so the strict evaluator can audit the same
weights under the frozen v4 runtime without silently rewriting provenance.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parents[2]
PROFILE = (
    ROOT
    / "experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles"
    / "normalization_n100.json"
)
VERSIONS = {
    "canonical_training_version": 2,
    "cost_semantics_version": 4,
    "dispatch_clock_version": 1,
    "completion_guard_version": 1,
    "hard4_admission_version": 4,
    "lazy_certificate_decoder_version": 4,
    "depot_noop_version": 1,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source = Path(args.source).resolve()
    output = Path(args.output).resolve()
    manifest_path = output.parent / "transfer_manifest.json"
    if output.exists() or manifest_path.exists():
        parser.error("refusing to overwrite output")

    checkpoint = torch.load(source, map_location="cpu", weights_only=False)
    if "model_state_dict" not in checkpoint:
        raise ValueError("source checkpoint has no model_state_dict")
    old_args = checkpoint.get("args", {})
    old_args = vars(old_args) if hasattr(old_args, "__dict__") else dict(old_args)
    if int(old_args.get("graph_size", -1)) != 100:
        raise ValueError("only the frozen N100 transfer is supported")

    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    wrapped = copy.deepcopy(checkpoint)
    runtime_args = dict(old_args)
    runtime_args.update(VERSIONS)
    runtime_args.update(
        canonical_validation_seed=2026111501,
        canonical_normalization_profile_sha256=sha256(PROFILE),
        postdecode_underfilled_sanitizer=False,
        depot_noop_fix=True,
    )
    wrapped["args"] = runtime_args
    wrapped["normalization_profile"] = profile
    wrapped["checkpoint_role"] = "legacy_weight_transfer_candidate"
    wrapped["weight_transfer_provenance"] = {
        "source_checkpoint": str(source),
        "source_checkpoint_sha256": sha256(source),
        "source_epoch": checkpoint.get("epoch"),
        "source_args": old_args,
        "source_training_semantics": "legacy; not asserted to be v4",
        "runtime_evaluation_semantics": VERSIONS,
        "purpose": "initialization/evaluation diagnostic only; not a v4-trained result",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(wrapped, output)
    manifest = {
        "status": "completed",
        "source_sha256": sha256(source),
        "output_sha256": sha256(output),
        "profile_sha256": sha256(PROFILE),
        "versions": VERSIONS,
        "claim_boundary": wrapped["weight_transfer_provenance"]["purpose"],
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
