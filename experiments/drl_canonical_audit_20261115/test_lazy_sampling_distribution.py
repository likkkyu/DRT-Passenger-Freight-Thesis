"""Distribution and joint-likelihood unit test for lazy proposal sampling."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SNAP = ROOT / "experiments/evaluation_alignment_20261103/snapshot"
sys.path.insert(0, str(SNAP))
sys.path.insert(0, str(HERE))

import torch  # noqa: E402


class FakeState:
    _hard4_admission_version = 4
    reject_index = 99

    def __init__(self, valid):
        self.valid = set(valid)
        self.proposals = {}

    def _hard4_certify_one(self, row, node, _mask):
        self.proposals.setdefault(row, []).append(int(node))
        return int(node) in self.valid

    def _hard4_materialize_full(self, mask, _rows):
        return mask


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--samples", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=61115)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        parser.error("Refusing to overwrite output")

    from lazy_decoder_v4 import install
    from nets.attention_model import AttentionModel

    install()
    logits = torch.tensor([0.2, 1.0, -0.4, 0.7], dtype=torch.float64)
    log_p = torch.log_softmax(logits, dim=0)
    valid = (1, 3)
    expected = torch.softmax(logits[list(valid)], dim=0)

    torch.manual_seed(args.seed)
    model = object.__new__(AttentionModel)
    model.decode_type = "sampling"
    state = FakeState(valid)
    model._lazy_certificate_state = state
    batch_log_p = log_p.repeat(args.samples, 1)
    mask = torch.zeros_like(batch_log_p, dtype=torch.bool)
    selected = model._select_node(batch_log_p, mask)
    empirical = torch.tensor(
        [(selected == node).double().mean() for node in valid], dtype=torch.float64
    )
    max_frequency_error = float((empirical - expected).abs().max())

    torch.manual_seed(args.seed + 1)
    single_state = FakeState(valid)
    model._lazy_certificate_state = single_state
    chosen = int(model._select_node(log_p[None, :], mask[:1])[0])
    proposals = single_state.proposals[0]
    remaining = torch.zeros(4, dtype=torch.bool)
    manual_joint = 0.0
    for proposal in proposals:
        conditional = torch.log_softmax(logits.masked_fill(remaining, -math.inf), dim=0)
        manual_joint += float(conditional[proposal])
        if proposal not in valid:
            remaining[proposal] = True
    observed_joint = float(model._lazy_certificate_joint_log_p[0])
    joint_error = abs(manual_joint - observed_joint)

    tolerance = 0.015
    status = (
        "passed"
        if max_frequency_error <= tolerance
        and joint_error <= 1e-12
        and chosen in valid
        else "failed"
    )
    report = {
        "status": status,
        "scope": "synthetic distribution unit test; not model-quality evidence",
        "samples": args.samples,
        "seed": args.seed,
        "valid_actions": list(valid),
        "expected_probabilities": expected.tolist(),
        "empirical_probabilities": empirical.tolist(),
        "max_frequency_error": max_frequency_error,
        "frequency_tolerance": tolerance,
        "single_proposals": proposals,
        "single_selected": chosen,
        "manual_joint_log_probability": manual_joint,
        "observed_joint_log_probability": observed_joint,
        "joint_error": joint_error,
    }
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if status != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
