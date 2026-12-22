"""Fail closed on formal transfer protocol and orchestration source drift."""

from __future__ import annotations

import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "experiments/drl_canonical_audit_20261115/FORMAL_LAZY_V4_TRANSFER_PROTOCOL.json": "e7c7efc0c41e27f42d4ba12b9b6f111a93983c46e52d4096f4bb185e5a9412cc",
    "experiments/drl_canonical_audit_20261115/train_lazy_v4_transfer.py": "ab1241400b474180a77b25afe32aee93ddf0534e38a3ee416f8b3f3cd6751905",
    "experiments/drl_canonical_audit_20261115/make_lazy_v4_transfer_checkpoint.py": "54be7f11116243fb4453e611d6b6805a81e435cd535b73260804b560ab6a8925",
    "experiments/drl_canonical_audit_20261115/verify_lazy_transfer_formal_seed.py": "5fe08f50b8a8c0da11e6ac1f75b04de198450dc6134d08bda040af854971b05f",
    "experiments/drl_canonical_audit_20261115/freeze_lazy_transfer_formal.py": "4f96c88dae83103a78e5c3127f3e6a794be699a9f58177f56aaa82368c67585a",
    "experiments/drl_canonical_audit_20261115/analyze_lazy_transfer_formal.py": "6ab5d0df136b0bbcb31edc7ffa0ffdd778530d4171038b95e810852ea547c12e",
    "experiments/drl_canonical_audit_20261115/run_lazy_transfer_formal_train.sh": "70b21cff35434e7877ed061754b1ba62e2eb08584bc03f8874eafe3c66e6237f",
    "experiments/drl_canonical_audit_20261115/run_lazy_transfer_formal_test.sh": "feeaf86d6dff3af003f17c75c6a049686d381d27ef34cb18e7e481181e926442"
}


def main() -> None:
    mismatches = []
    for relative, expected in EXPECTED.items():
        path = ROOT / relative
        observed = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if observed != expected:
            mismatches.append({"path": relative, "expected": expected, "observed": observed})
    if mismatches:
        raise SystemExit(f"Formal lazy source drift: {mismatches}")
    print(f"FORMAL LAZY SOURCE CHECK PASSED: {len(EXPECTED)} files")


if __name__ == "__main__":
    main()
