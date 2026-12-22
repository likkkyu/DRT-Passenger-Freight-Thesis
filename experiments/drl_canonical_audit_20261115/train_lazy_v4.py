"""Canonical N100 training entry for the lazy certificate proposal policy."""

from pathlib import Path

import train_canonical as base


HERE = Path(__file__).resolve().parent


def _install_stack() -> None:
    from clock_patch import install as install_clock
    from timing_candidate import install as install_timing
    from completion_guard import install as install_completion
    from admission_lazy_v4 import install as install_admission
    from lazy_decoder_v4 import install as install_decoder
    from run_v3 import install_policy
    from depot_noop import install as install_depot_noop

    install_clock()
    install_timing()
    install_completion()
    install_admission()
    install_policy("learned")
    install_depot_noop()
    install_decoder()


base._install_stack = _install_stack
base.VERSIONS = {
    "canonical_training_version": 2,
    "cost_semantics_version": 4,
    "dispatch_clock_version": 1,
    "completion_guard_version": 1,
    "hard4_admission_version": 4,
    "lazy_certificate_decoder_version": 4,
    "depot_noop_version": 1,
}
base.HARD4_SOURCE = HERE / "admission_lazy_v4.py"
base.LAUNCHER_SOURCE = Path(__file__).resolve()
base.EXTRA_SOURCE_FILES = {
    "lazy_decoder": HERE / "lazy_decoder_v4.py",
    "canonical_base_launcher": HERE / "train_canonical.py",
}


if __name__ == "__main__":
    base.main()
