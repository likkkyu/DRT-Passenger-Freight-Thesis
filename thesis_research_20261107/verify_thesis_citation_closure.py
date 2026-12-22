#!/usr/bin/env python3
"""Verify bidirectional closure between thesis citations and the reference master."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REFERENCE_MASTER = ROOT / "thesis_reference_master_20261120.md"
SOURCE_FILES = [
    ROOT / "thesis_front_matter_chapter_1_draft_20261120.md",
    ROOT / "thesis_chapter_2_literature_v2_20261120.md",
    ROOT / "thesis_chapter_3_dynamic_model_draft_20261120.md",
    ROOT / "thesis_chapter_4_dynamic_algorithm_draft_20261120.md",
    ROOT / "thesis_chapter_5_experiments_results_draft_20261120.md",
    ROOT / "thesis_chapter_6_discussion_conclusion_draft_20261120.md",
    ROOT / "thesis_appendix_evidence_index_20261120.md",
]


def normalize_doi(value: str) -> str:
    return value.strip().rstrip(".,;").lower()


def extract_dois(text: str) -> set[str]:
    """Extract DOI URLs while preserving balanced parentheses inside old DOIs."""
    marker = "https://doi.org/"
    results: set[str] = set()
    start = 0
    while True:
        pos = text.find(marker, start)
        if pos < 0:
            break
        cursor = pos + len(marker)
        balance = 0
        chars: list[str] = []
        while cursor < len(text):
            char = text[cursor]
            if char == "(":
                balance += 1
                chars.append(char)
            elif char == ")":
                if balance > 0:
                    balance -= 1
                    chars.append(char)
                else:
                    break
            elif char.isspace() or char in "]}<>":
                break
            else:
                chars.append(char)
            cursor += 1
        doi = normalize_doi("".join(chars))
        if doi:
            results.add(doi)
        start = max(cursor, pos + len(marker))
    return results


def extract_openreview_ids(text: str) -> set[str]:
    return set(
        re.findall(
            r"https?://openreview\.net/forum\?id=([A-Za-z0-9_-]+)",
            text,
            flags=re.IGNORECASE,
        )
    )


def main() -> int:
    master_text = REFERENCE_MASTER.read_text(encoding="utf-8")
    source_text = "\n".join(path.read_text(encoding="utf-8") for path in SOURCE_FILES)

    master_dois = extract_dois(master_text)
    used_dois = extract_dois(source_text)
    master_openreview = extract_openreview_ids(master_text)
    used_openreview = extract_openreview_ids(source_text)

    missing_from_master = sorted(used_dois - master_dois)
    uncited_in_text = sorted(master_dois - used_dois)
    openreview_missing = sorted(used_openreview - master_openreview)
    openreview_uncited = sorted(master_openreview - used_openreview)

    reference_block = master_text.split("## 2. 核心参考文献", 1)[1].split(
        "## 3. 年份与著录注意项", 1
    )[0]
    numbered_entries = [
        int(number)
        for number in re.findall(r"^(\d+)\. ", reference_block, flags=re.MULTILINE)
    ]
    expected_entries = list(range(1, 69))

    print(f"reference_entries={len(numbered_entries)}")
    print(f"reference_sequence_ok={numbered_entries == expected_entries}")
    print(f"master_dois={len(master_dois)} used_dois={len(used_dois)}")
    print(
        "master_openreview="
        f"{len(master_openreview)} used_openreview={len(used_openreview)}"
    )
    print(f"used_not_in_master={missing_from_master}")
    print(f"master_not_used={uncited_in_text}")
    print(f"openreview_used_not_in_master={openreview_missing}")
    print(f"openreview_master_not_used={openreview_uncited}")

    passed = (
        numbered_entries == expected_entries
        and not missing_from_master
        and not uncited_in_text
        and not openreview_missing
        and not openreview_uncited
        and len(master_dois) == 55
        and all(url in master_text and url in source_text for url in (
            "https://qh.sz.gov.cn/sygnan/qhzx/dtzx/content/post_12993021.html",
            "https://xxgk.mot.gov.cn/2020/jigou/ysfws/202401/t20240102_3979968.html",
            "https://xxgk.mot.gov.cn/jigou/ysfws/202408/t20240815_4150466.html",
            "https://xzfg.moj.gov.cn/front/law/detail?LawID=1775",
            "https://xxgk.mot.gov.cn/jigou/ysfws/202607/t20260703_4208739.html",
            "https://www.openstreetmap.org/copyright",
            "https://github.com/ni1o1/transbigdata/blob/main/docs/source/gallery/data/TaxiData-Sample.csv",
            'https://www.mot.gov.cn/hudong/zaixianfangtan/202512/t20251217_4181823.html',
            'https://www.mot.gov.cn/xinwen/jiaotongyaowen/202608/t20260814_4214268.html',
            'https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202512/W020251231726284332528.pdf',
            'https://www.szmc.net/jituagaikuang/touzizheguanxi/niandubaogao/202506/105069.html',
            'https://committees.parliament.uk/writtenevidence/107531/html',
        ))
        and len(master_openreview) == 1
    )
    print(f"citation_closure={'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
