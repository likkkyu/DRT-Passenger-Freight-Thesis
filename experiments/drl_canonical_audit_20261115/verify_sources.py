"""Fail closed if the frozen canonical Stage-A source stack drifts."""

from __future__ import annotations

import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "experiments/evaluation_alignment_20261103/snapshot/state_mcvrptw_v2.py": "bb5668b2aa65c70558293b61fe9d596f942fd827207c023a15e8f57b00f90e96",
    "experiments/evaluation_alignment_20261103/snapshot/problem_mcvrptw_v2.py": "d003d1bb87a89e414df4c5921f275f97ff5d586dbf5174140e1bc29a8033cc43",
    "experiments/evaluation_alignment_20261103/snapshot/nets/attention_model.py": "c2556d6c4baf0aaaa0d847b6033cc5ccc8b0d28daed8a5ea6ecb2c1dacfaee25",
    "experiments/evaluation_alignment_20261103/snapshot/run_training_optimized.py": "4d5f65cd8afd7dfd3f9d06215b2f94d9b80debbce19555692297b0433bdd523d",
    "experiments/dispatch_clock_fix_20261106/clock_patch.py": "9b9fa308db5068523c3e011945d56c46eca1f623c7c51432fd170b14bd859297",
    "experiments/evaluation_alignment_20261103/snapshot/experiments/sensitivity_20261030/timing_candidate.py": "fe43b6c1896f4d3eb5e2318c9f2f33c9acfc3508625b22ecf7799bb5b708e6b6",
    "experiments/evaluation_alignment_20261103/snapshot/experiments/sensitivity_20261030/completion_guard.py": "e6698d86a40aa7455ff1da4ae18e443ae00a20f3bce7d37584942b32a31db090",
    "experiments/hard4_speed_20261106/admission_targeted.py": "a0c8c82fe7928e0321341497904f07d3d45d5076b0a28824c96841799b5b6e62",
    "experiments/evaluation_alignment_20261103/snapshot/experiments/reject_ablation_20261029/depot_noop.py": "1c14b205a31d37a351eeaaa59e7d810fb74c8d4eae68a4ccf13f2292e7067ba5",
    "experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n100.json": "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316",
    "experiments/drl_canonical_audit_20261115/train_canonical.py": "7160b30f3d1505d5489e073d929244d053a1babdab7f9c930a6636ec2fc52669",
    "experiments/drl_canonical_audit_20261115/evaluate_canonical.py": "e7fd45cfb4e2525e5095513d5c303cd21e38e31cd5b7e6c980b2a321120639e6",
    "experiments/drl_canonical_audit_20261115/audit_common.py": "47b122896316c335c04e25e31a9515b1d64f499f019b35b10bdedd7d96d3a328",
    "experiments/drl_canonical_audit_20261115/run_stage_a.sh": "ea39acc6d921b3b5a3cfa0813977d51254234864e8aae7cb6ca3cc7ea95424cf",
    "experiments/drl_canonical_audit_20261115/verify_stage_a.py": "02f885183b4761ca5cd1dc0ecdc8e544bd8121fef8334d3831c85497d1c05337"
}


def main() -> None:
    mismatches = []
    for relative, expected in EXPECTED.items():
        path = ROOT / relative
        observed = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if observed != expected:
            mismatches.append({"path": relative, "expected": expected, "observed": observed})
    if mismatches:
        raise SystemExit(f"Canonical source drift: {mismatches}")
    print(f"SOURCE CHECK PASSED: {len(EXPECTED)} files")


if __name__ == "__main__":
    main()
