"""Freeze formal checkpoint hashes only after all predeclared seeds pass."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SEEDS = [314159, 271828, 161803]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("formal_root")
    args = parser.parse_args()
    root = Path(args.formal_root).resolve()
    output = root / "FROZEN_CHECKPOINTS.json"
    if output.exists(): parser.error("refusing to overwrite frozen manifest")
    checkpoints = []
    for seed in SEEDS:
        run = root / f"seed_{seed}"
        verdict = json.loads((run / "FORMAL_SEED_VERDICT.json").read_text())
        if verdict.get("status") != "passed" or verdict.get("seed") != seed:
            raise ValueError(f"formal seed did not pass: {seed}")
        checkpoint = run / "outputs/pomo_n100_optimized/model_best.pt"
        checkpoints.append({"seed": seed, "path": str(checkpoint), "sha256": sha(checkpoint)})
    protocol = Path(__file__).with_name("FORMAL_LAZY_V4_TRANSFER_PROTOCOL.json")
    result = {
        "status": "frozen_before_final_test",
        "protocol_sha256": sha(protocol),
        "final_dataset_seed": 2026111901,
        "final_instances": 100,
        "checkpoints": checkpoints,
    }
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
