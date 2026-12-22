#!/usr/bin/env python3
"""Check canonical notation and equation numbering in Chapters 3 and 4."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CHAPTER_3 = ROOT / "thesis_chapter_3_dynamic_model_draft_20261120.md"
CHAPTER_4 = ROOT / "thesis_chapter_4_dynamic_algorithm_draft_20261120.md"
LEDGER = ROOT / "thesis_terminology_notation_ledger_20261120.md"


def equation_numbers(text: str, chapter: int) -> list[int]:
    return [
        int(value)
        for value in re.findall(rf"\\tag\{{{chapter}-(\d+)\}}", text)
    ]


def main() -> int:
    chapter_3 = CHAPTER_3.read_text(encoding="utf-8")
    chapter_4 = CHAPTER_4.read_text(encoding="utf-8")
    ledger = LEDGER.read_text(encoding="utf-8")
    combined = chapter_3 + "\n" + chapter_4

    eq3 = equation_numbers(chapter_3, 3)
    eq4 = equation_numbers(chapter_4, 4)

    banned = {
        r"\mathcal P_v^k": "plan pool must use \\mathscr P_v^k",
        r"\rho_v^k": "vehicle execution plan must use \\chi_v^k",
        r"\rho_{v,\mathrm{done}}^k": "executed history must use \\chi",
        r"\sigma\setminus j": "paired removal must use \\sigma\\ominus j",
        r"|M_v^k|": "movable-request set must use \\mathcal M_v^k",
        r"\mathcal C(c)": "candidate must use \\mathfrak c",
        r"K(c)": "candidate must use \\mathfrak c",
        r"\operatorname{key}(c)": "candidate must use \\mathfrak c",
        r"T_v^{\mathrm{return}}": "return time must use R_{vg}",
        r"R_v^{\mathrm{done}}": "completed requests must use \\mathcal I_v^{\\mathrm{cmp}}",
        r",L^P,L^C,D_v^{\mathrm{flex}}": "lateness must use Lambda; L is reserved for load",
        r"(c)\le \widehat T": "candidate must use \\mathfrak c",
        r"\mathrm{completed}}(c)": "candidate must use \\mathfrak c",
        r",H_v\right)": "certificate margin must use scalar minimum and total summaries",
        r"\boldsymbol{\mu}_v": "certificate stores scalar minimum and total margins",
        r"b_i^k": "rejection decision must use z_i^k; b_v^k is the frozen target",
    }
    required = {
        r"\chi_v^k=\chi_{v,\mathrm{done}}^k": "execution-plan decomposition",
        r"\mathscr P_v^k=": "execution-compatible plan pool",
        r"\mathcal M_v^k": "movable old-request set",
        r"\sigma\ominus j": "paired removal operator",
        r"\mu_v^{\min},\mu_v^{\sum}": "hard-constraint margin summaries",
        r"\mathfrak c": "single-vehicle candidate",
        r"z_i^k": "order-rejection decision",
        r"\Lambda_v^P,\Lambda_v^C": "passenger and cargo lateness",
    }

    banned_hits = {
        token: reason for token, reason in banned.items() if token in combined
    }
    missing_required = {
        token: meaning for token, meaning in required.items() if token not in combined
    }
    ledger_tokens = [
        r"\chi_v^k",
        r"\mathscr P_v^k",
        r"\mathcal M_v^k",
        r"\sigma\ominus j",
        r"\mu_v^{\min},\mu_v^{\sum}",
        r"\mathfrak c",
        r"z_i^k",
        r"\Lambda_v^P,\Lambda_v^C",
    ]
    missing_ledger = [token for token in ledger_tokens if token not in ledger]

    eq3_ok = eq3 == list(range(1, 54))
    eq4_ok = eq4 == list(range(1, 14))
    passed = (
        eq3_ok
        and eq4_ok
        and not banned_hits
        and not missing_required
        and not missing_ledger
    )

    print(f"chapter3_equations={len(eq3)} continuous={eq3_ok}")
    print(f"chapter4_equations={len(eq4)} continuous={eq4_ok}")
    print(f"banned_notation_hits={banned_hits}")
    print(f"missing_canonical_notation={missing_required}")
    print(f"canonical_tokens_not_in_ledger={missing_ledger}")
    print(f"notation_audit={'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
