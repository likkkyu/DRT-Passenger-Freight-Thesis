#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$script_dir"

./assemble_thesis_markdown.sh
python3 verify_thesis_citation_closure.py
python3 verify_thesis_notation.py
python3 verify_thesis_model_contract.py
python3 verify_thesis_algorithm_contract.py
python3 verify_thesis_statistics_contract.py
python3 verify_thesis_narrative_contract.py
python3 verify_thesis_availability_contract.py

python3 - <<'PY'
from pathlib import Path
import re
import sys

root = Path(".")
draft = root / "thesis_full_draft_20261120.md"
text = draft.read_text(encoding="utf-8")

images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
missing_images = [path for path in images if not (root / path).exists()]
reference_block = text.split("# 参考文献", 1)[1].split(
    "# 附录：证据与复现索引", 1
)[0]
reference_numbers = [
    int(number)
    for number in re.findall(r"^(\d+)\. ", reference_block, flags=re.MULTILINE)
]
work_markers = [
    marker
    for marker in (
        "图4-1尚需正式绘制",
        "作者核对项",
        "写作核对项",
        "本章参考文献占位",
        "文稿说明",
        "TODO",
        "TBD",
    )
    if marker in text
]

passed = (
    len(images) == 13
    and not missing_images
    and reference_numbers == list(range(1, 61))
    and not work_markers
)
print(f"integrated_lines={text.count(chr(10)) + 1}")
print(f"embedded_images={len(images)} missing_images={missing_images}")
print(
    f"reference_entries={len(reference_numbers)} "
    f"continuous={reference_numbers == list(range(1, 61))}"
)
print(f"work_markers={work_markers}")
print(f"manuscript_audit={'PASS' if passed else 'FAIL'}")
sys.exit(0 if passed else 1)
PY
