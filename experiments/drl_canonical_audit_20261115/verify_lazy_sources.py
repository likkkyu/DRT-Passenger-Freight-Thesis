"""Fail closed on source drift for the lazy-certificate N100 GPU gate."""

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
    "experiments/evaluation_alignment_20261103/snapshot/experiments/reject_ablation_20261029/depot_noop.py": "1c14b205a31d37a351eeaaa59e7d810fb74c8d4eae68a4ccf13f2292e7067ba5",
    "experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n100.json": "51313f12ca85cb402419ff3c15454457fc0884b96fde50b338dad54d66163316",
    "experiments/hard4_speed_20261106/admission_targeted.py": "a0c8c82fe7928e0321341497904f07d3d45d5076b0a28824c96841799b5b6e62",
    "experiments/drl_canonical_audit_20261115/train_canonical.py": "7160b30f3d1505d5489e073d929244d053a1babdab7f9c930a6636ec2fc52669",
    "experiments/drl_canonical_audit_20261115/evaluate_canonical.py": "e7fd45cfb4e2525e5095513d5c303cd21e38e31cd5b7e6c980b2a321120639e6",
    "experiments/drl_canonical_audit_20261115/audit_common.py": "47b122896316c335c04e25e31a9515b1d64f499f019b35b10bdedd7d96d3a328",
    "experiments/drl_canonical_audit_20261115/admission_lazy_v4.py": "3198ac9799409698134985b089f51197714ede24128438e9a28fce0f4ebc0a93",
    "experiments/drl_canonical_audit_20261115/lazy_decoder_v4.py": "5eaa413ea02de6602e63117dd87f2532b4323d967e7d3200282f41cb78f66a4c",
    "experiments/drl_canonical_audit_20261115/generated_target_mask_v4.py": "e60a17bee8ec583baf99ee44adf0019cff4591b9077888de3bd1b805fb1dfdf9",
    "experiments/drl_canonical_audit_20261115/train_lazy_v4.py": "46f9f14762e780b6f56af799d86d7d3b196c649d28e68d31083077700c89477a",
    "experiments/drl_canonical_audit_20261115/evaluate_lazy_v4_canonical.py": "5ce5d743ae17d9e80c7c7e452b2c3b67b1b50c18da3afef684bb1bc99d482dce",
    "experiments/drl_canonical_audit_20261115/profile_admission_overhead.py": "38413311a174a9c4ba3ea3368ec35462efd4130d3a5d7da49bbac0d72251459b",
    "experiments/drl_canonical_audit_20261115/run_lazy_speed_gate.sh": "48080881d63c895de7206a09b37bbce3077d5a722bcee26a47fc0a52b0bd81ac",
    "experiments/drl_canonical_audit_20261115/verify_lazy_speed_gate.py": "72d7b9fbb12721afdfa17a5bff017892e4c62ddaa8435067a9421fcafab75b44",
}


def main() -> None:
    mismatches = []
    for relative, expected in EXPECTED.items():
        path = ROOT / relative
        observed = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if observed != expected:
            mismatches.append({"path": relative, "expected": expected, "observed": observed})
    if mismatches:
        raise SystemExit(f"Lazy source drift: {mismatches}")
    print(f"LAZY SOURCE CHECK PASSED: {len(EXPECTED)} files")


if __name__ == "__main__":
    main()
