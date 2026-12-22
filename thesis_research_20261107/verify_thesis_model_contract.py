#!/usr/bin/env python3
"""Verify that Chapter 3 and the event simulator share the core model contract."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CHAPTER = ROOT / "thesis_chapter_3_dynamic_model_draft_20261120.md"
EVENTS = ROOT / "dynamic_events.py"
SUFFIX = ROOT / "dynamic_suffix.py"


def missing(text: str, anchors: dict[str, str]) -> dict[str, str]:
    return {name: token for name, token in anchors.items() if token not in text}


def main() -> int:
    chapter = CHAPTER.read_text(encoding="utf-8")
    events = EVENTS.read_text(encoding="utf-8")
    suffix = SUFFIX.read_text(encoding="utf-8")

    chapter_contract = {
        "observable-order-set": r"i\in\mathcal I_k^{\mathrm{vis}}",
        "information-filtration": r"\mathscr H_k",
        "nonanticipative-policy": r"\pi_k\text{关于信息集 }\mathscr H_k\text{可测}",
        "execution-decomposition": r"\chi_v^k=\chi_{v,\mathrm{done}}^k",
        "frozen-operation-in-plan": r"\oplus\kappa_v^k",
        "flexible-suffix-in-plan": r"\oplus\sigma_v^k",
        "frozen-state-projection": r"\widetilde s_v^k=\Gamma(s_v^k,\kappa_v^k)",
        "rejection-variable": r"x_i^k,z_i^k",
        "commitment-ledger-update": r"\mathcal I_{v,k}^{\mathrm{req},+}",
        "new-order-destination": r"y_{iv}^k=\gamma_{iv}^k+\sum_{g\in\mathcal G_v}w_{ivg}^k",
        "dispatch-implies-assignment": r"w_{ivg}^k\le u_{vg}^k",
        "dispatch-only-accepted": r"w_{ivg}^k\le x_i^k",
        "dispatch-vehicle-link": r"w_{ivg}^k\le y_{iv}^k",
        "dispatch-hard-four": (
            r"\sum_{i\in\mathcal I_k^{\mathrm{vis}}}w_{ivg}^k"
            "\n"
            r"\ge m u_{vg}^k"
        ),
        "depot-route-feasibility": r"\mathcal F_0\!\left(S_k;\{i:w_{ivg}^k=1\}\right)",
        "depot-availability-guard": r"\land\quad\phi_v^k=\text{车场可用}",
        "d2-intermediate-pruning-set": r"\mathcal G_i^j(\sigma,S_k)",
        "d2-intermediate-minimum": r"\sigma_i;m=1",
        "empty-suffix-return": r"q_v=0",
        "named-vehicle-turnaround": r"D_{v,g+1}\ge R_{vg}+\delta",
    }
    event_contract = {
        "commit-on-departure": 'vehicle.phase = "committed"',
        "lock-destination": "vehicle.locked_node = node",
        "lock-arrival": "vehicle.locked_arrival = arrival",
        "lock-service-start": "vehicle.locked_start = start",
        "lock-service-finish": "vehicle.locked_finish = finish",
        "project-committed-operation": "def _project_committed(self, vehicle):",
        "turnaround-phase": 'vehicle.phase = "turnaround"',
        "depot-only-after-turnaround": 'vehicle.phase = "depot"',
        "commitment-ledger-add": "vehicle.required.add(order)",
        "turnaround-resets-completions": "vehicle.completed.clear()",
        "turnaround-resets-commitments": "vehicle.required.clear()",
        "return-exact-commitment-ledger": "vehicle.completed != vehicle.required",
    }
    suffix_contract = {
        "strict-vehicle-ledger": "not (onboard | completed) <= required",
        "all-commitments-completed": "if not required <= completed:",
        "hard-four-checked": "if len(completed) < minimum_orders:",
        "empty-load-on-return": "if onboard:",
        "closing-and-duration": "returned > closing + TIME_TOLERANCE_MINUTES",
        "d2-temporary-ledger-removal": "required=tuple(sorted(required - {old}))",
        "d2-intermediate-minimum": "minimum_orders=1",
    }

    missing_chapter = missing(chapter, chapter_contract)
    missing_events = missing(events, event_contract)
    missing_suffix = missing(suffix, suffix_contract)
    forbidden_chapter = [token for token in (r"b_i^k",) if token in chapter]

    passed = not (
        missing_chapter or missing_events or missing_suffix or forbidden_chapter
    )
    print(f"chapter_contracts={len(chapter_contract)} missing={missing_chapter}")
    print(f"event_contracts={len(event_contract)} missing={missing_events}")
    print(f"suffix_contracts={len(suffix_contract)} missing={missing_suffix}")
    print(f"forbidden_chapter_tokens={forbidden_chapter}")
    print(f"model_contract_audit={'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
