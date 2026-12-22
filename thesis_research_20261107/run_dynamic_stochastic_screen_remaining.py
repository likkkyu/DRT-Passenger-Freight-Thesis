"""Run the remaining frozen stochastic-screen arms sequentially.

The D1-M corrected arm is intentionally excluded because it was completed
before this runner was created.  Existing output directories are never
overwritten or silently skipped.
"""

import json
import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CASES = HERE / "dynamic_stochastic_screen_d1_m_v1" / "cases.pt"
COMMON = [
    "--cases", "8",
    "--case-seed", "741208",
    "--cases-file", str(CASES),
    "--dynamic-shares", "0.5",
    "--caps", "5",
    "--answer-windows", "45",
    "--admissions", "hold_50",
    "--commitment-diagnostics",
    "--lead-min", "60",
    "--lead-max", "150",
]


def arm(name, policy, pool, *, cv=None, guard=False, budget=0.0):
    args = [
        sys.executable, str(HERE / "dynamic_pilot.py"),
        "--output", str(HERE / name),
        "--scope", "Frozen stochastic robustness screen; not independent confirmation.",
        *COMMON,
        "--policies", policy,
        "--plan-pool-size", str(pool),
    ]
    if cv is not None:
        args.extend([
            "--traffic-cv", str(cv),
            "--traffic-correlation", "0.50",
            "--traffic-block-minutes", "30",
            "--traffic-replications", "20",
        ])
    if guard:
        args.extend([
            "--commitment-guard",
            "--commitment-budget", str(budget),
        ])
    return name, args


ARMS = [
    arm("dynamic_stochastic_screen_d1_h_v1", "insertion", 1, cv=0.20),
    arm("dynamic_stochastic_screen_d2_m_v1", "resequence", 4, cv=0.10),
    arm("dynamic_stochastic_screen_d2_h_v1", "resequence", 4, cv=0.20),
    arm("dynamic_stochastic_screen_b10_m_v1", "resequence", 4,
        cv=0.10, guard=True, budget=10.0),
    arm("dynamic_stochastic_screen_b10_h_v1", "resequence", 4,
        cv=0.20, guard=True, budget=10.0),
    arm("dynamic_stochastic_screen_b00_m_v1", "resequence", 4,
        cv=0.10, guard=True, budget=0.0),
    arm("dynamic_stochastic_screen_b00_h_v1", "resequence", 4,
        cv=0.20, guard=True, budget=0.0),
    arm("dynamic_stochastic_screen_d1_c0_v1", "insertion", 1),
    arm("dynamic_stochastic_screen_d2_c0_v1", "resequence", 4),
    arm("dynamic_stochastic_screen_b10_c0_v1", "resequence", 4,
        guard=True, budget=10.0),
    arm("dynamic_stochastic_screen_b00_c0_v1", "resequence", 4,
        guard=True, budget=0.0),
]


def main():
    if not CASES.is_file():
        raise FileNotFoundError(CASES)
    for index, (name, command) in enumerate(ARMS, start=1):
        output = HERE / name
        if output.exists():
            raise FileExistsError(
                f"refusing to overwrite or skip existing arm: {output}")
        print(f"[{index}/{len(ARMS)}] starting {name}", flush=True)
        subprocess.run(command, cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
        summary = json.loads((output / "summary.json").read_text())
        print(json.dumps({
            "arm": name,
            "status": summary["status"],
            "rows": summary["independently_audited"],
            "rows_sha256": summary["rows_sha256"],
        }, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
