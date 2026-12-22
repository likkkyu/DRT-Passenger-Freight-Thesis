#!/usr/bin/env python3
"""Verify that Chapter 4 describes the implemented online algorithm."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CHAPTER = ROOT / "thesis_chapter_4_dynamic_algorithm_draft_20261120.md"
EVENTS = ROOT / "dynamic_events.py"
SUFFIX = ROOT / "dynamic_suffix.py"


def missing(text: str, anchors: dict[str, str]) -> dict[str, str]:
    return {name: token for name, token in anchors.items() if token not in text}


def function_body(text: str, name: str, next_name: str) -> str:
    start = text.index(f"    def {name}(")
    end = text.index(f"    def {next_name}(", start)
    return text[start:end]


def main() -> int:
    chapter = CHAPTER.read_text(encoding="utf-8")
    events = EVENTS.read_text(encoding="utf-8")
    suffix = SUFFIX.read_text(encoding="utf-8")
    decision_epoch = function_body(events, "_decision_epoch", "_refresh_plan_pools")

    chapter_contract = {
        "visible-initial-routes": r"r_i\le0",
        "admission-order-branch": "admission ≠ immediate",
        "d1-order-preserving-insertion": r"\operatorname{Ins}_i(\sigma)",
        "d2-intermediate-set": r"\mathcal G_i^j(\sigma,S_k)",
        "d2-intermediate-minimum": "minimum_orders=1",
        "d2-final-full-replay": "cert ← SuffixReplay(s̃, σ')",
        "plan-pool": r"\mathscr P_v^k",
        "plan-pool-execution-sync": r"\mathscr P_v^{k+}",
        "background-refresh": "D2-MP计划池维护",
        "return-certificate": r"R_{vg}",
        "lateness-certificate": r"\Lambda_v^P,\Lambda_v^C",
        "hard-margin-summaries": r"\mu_v^{\min},\mu_v^{\sum}",
        "deterministic-key": r"K(\mathfrak c)=\left(R_{vg}(\mathfrak c)",
        "atomic-ledger-update": "新订单加入该车次必服务集合",
        "pickup-promise-metric": r"T_j^p(\mathfrak c)\)指取件服务开始时刻",
        "delivery-promise-metric": r"T_j^d(\mathfrak c)\)指送达节点到达时刻",
    }
    event_contract = {
        "initial-route-visible-only": (
            "if any(self.requests[order].release > EPS for order in orders):"
        ),
        "initial-route-hard-four": "len(orders) < minimum_orders",
        "admission-order-branch": 'if self.admission != "immediate":',
        "active-candidate-ranking": (
            "candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))"
        ),
        "atomic-ledger-add": "vehicle.required.add(order)",
        "atomic-status-update": 'request.status = "accepted"',
        "same-vehicle-plan-pool": "if candidate_vehicle != vehicle_id",
        "execution-compatible-alternative": (
            "if alternative and alternative[0] == node:"
        ),
        "background-refresh": "relocate_existing_pair_options(",
        "pickup-promise-field": 'item["pickup_start"]',
        "delivery-promise-field": 'item["delivery_arrival"]',
    }
    suffix_contract = {
        "d1-generator": "def insertion_options(",
        "d2-generator": "def relocate_one_pair_options(",
        "d2-temporary-ledger-removal": "required=tuple(sorted(required - {old}))",
        "d2-intermediate-minimum": "minimum_orders=1",
        "d2-final-ledger-restoration": "required=tuple(sorted(required | {order}))",
        "background-generator": "def relocate_existing_pair_options(",
        "minimum-hard-margin": "minimum_hard_slack: float",
        "total-hard-margin": "total_hard_slack: float",
    }

    missing_chapter = missing(chapter, chapter_contract)
    missing_events = missing(events, event_contract)
    missing_suffix = missing(suffix, suffix_contract)
    decision_launches = decision_epoch.count("self._launch_depot_batches(now)")
    decision_epoch_ok = decision_launches == 2
    forbidden_chapter = [
        token
        for token in (
            r"T_v^{\mathrm{return}}",
            r"R_v^{\mathrm{done}}",
            r",L^P,L^C,D_v^{\mathrm{flex}}",
            r"T_j^p(c)",
            r"T_j^d(c)",
            r"\mathrm{completed}}(c)",
            r"\boldsymbol{\mu}_v",
        )
        if token in chapter
    ]

    passed = not (
        missing_chapter
        or missing_events
        or missing_suffix
        or forbidden_chapter
        or not decision_epoch_ok
    )
    print(f"chapter_algorithm_contracts={len(chapter_contract)} missing={missing_chapter}")
    print(f"event_algorithm_contracts={len(event_contract)} missing={missing_events}")
    print(f"suffix_algorithm_contracts={len(suffix_contract)} missing={missing_suffix}")
    print(
        f"decision_epoch_depot_launches={decision_launches} "
        f"expected=2 ok={decision_epoch_ok}"
    )
    print(f"forbidden_algorithm_tokens={forbidden_chapter}")
    print(f"algorithm_contract_audit={'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
