"""Stage-A verifier configured for lazy certificate policy version 4."""

import verify_stage_a as base


base.EXPECTED_CHECKPOINT_ARGS = {
    **base.EXPECTED_CHECKPOINT_ARGS,
    "amp_dtype": "bf16",
    "canonical_training_version": 2,
    "cost_semantics_version": 4,
    "dispatch_clock_version": 1,
    "completion_guard_version": 1,
    "hard4_admission_version": 4,
    "lazy_certificate_decoder_version": 4,
    "depot_noop_version": 1,
}


if __name__ == "__main__":
    base.main()

