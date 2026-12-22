"""Deterministic CPU regression for lazy versus complete hard-four masking."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import signal
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SNAP = ROOT / "experiments/evaluation_alignment_20261103/snapshot"
for folder in reversed(
    (
        HERE,
        ROOT / "experiments/dispatch_clock_fix_20261106",
        ROOT / "experiments/hard4_speed_20261106",
        ROOT / "experiments/hard4_confirmation_20261106",
        SNAP / "experiments/sensitivity_20261030",
        SNAP,
    )
):
    sys.path.insert(0, str(folder))

import torch  # noqa: E402
from torch.utils.data import default_collate  # noqa: E402


def toy(n, start=10.0, width=0.2, split=False, passenger=False, demand=0.1):
    starts = [start] * n
    if split:
        starts = [10.0] * (n // 2) + [14.0] * (n - n // 2)
    return {
        "depot": torch.tensor([0.0, 0.0]),
        "loc": torch.tensor([[0.1, 0.0]] * n + [[0.2, 0.0]] * n),
        "time_windows": torch.tensor(
            [[value, value + width] for value in starts] + [[10.0, 16.0]] * n
        ),
        "node_type": torch.full((2 * n,), int(passenger)),
        "demand_passenger": (
            torch.tensor([demand] * n + [-demand] * n)
            if passenger
            else torch.zeros(2 * n)
        ),
        "demand_cargo": (
            torch.zeros(2 * n)
            if passenger
            else torch.tensor([demand] * n + [-demand] * n)
        ),
        "n_orders": torch.tensor(n),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("complete", "lazy"), required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        parser.error("Refusing to overwrite output")
    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("oracle regression timeout")),
    )
    signal.alarm(300)

    from clock_patch import install as install_clock
    from completion_guard import install as install_completion
    from state_mcvrptw_v2 import StateMCVRPPDTW as State

    install_clock()
    install_completion()
    if args.mode == "complete":
        from admission_lazy_v4 import STATS, clear, install

        install = lambda install=install: install(eager=True)
    else:
        from admission_lazy_v4 import STATS, clear, install
    install()

    state_kwargs = {
        "allow_reject": True,
        "deadlock_limit": 2,
        "max_concurrent_open_orders": 6,
        "min_orders_per_dispatch": 4,
        "enable_delivery_viability": True,
        "enable_viability_fallback": False,
        "relax_pickup_commitment_trip_time": False,
    }
    cases = [
        ("tight_four", toy(4)),
        ("late_four", toy(4, start=14.0)),
        ("only_three_decline", toy(3)),
        ("two_plus_two", toy(4, split=True)),
        ("eight_two_trips", toy(8, split=True)),
        ("capacity_impossible", toy(4, passenger=True, demand=1.1)),
    ]
    rows = []
    for name, sample in cases:
        clear()
        state = State.initialize(default_collate([sample]), **state_kwargs)
        actions = []
        n = int(sample["n_orders"])
        for _ in range(4 * n + 20):
            if state.all_finished():
                break
            mask = state.get_mask()
            available = (~mask[0, 0]).nonzero().flatten().tolist()
            service = sorted(
                (node for node in available if 1 <= node <= 2 * n), reverse=True
            )
            fallback = [node for node in (0, 2 * n + 1) if node in available]
            ranked = service + fallback
            if args.mode == "complete":
                node = ranked[0]
            else:
                node = next(
                    candidate
                    for candidate in ranked
                    if state._hard4_certify_one(0, candidate, mask)
                )
            actions.append(int(node))
            state = state.update(torch.tensor([node]), current_mask=mask)
        if not state.all_finished():
            raise AssertionError(f"unfinished case: {name}")
        rows.append({"case": name, "actions": actions, "stats": dict(STATS)})
    report = {"status": "passed", "mode": args.mode, "rows": rows}
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    signal.alarm(0)


if __name__ == "__main__":
    main()
