#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "$0")" && pwd)"
output="${1:-$script_dir/thesis_full_draft_20261120.md}"
temporary="$(mktemp)"
trap 'rm -f "$temporary"' EXIT

awk '
  /^# 论文题目$/ {title_next=1; next}
  title_next && /^## / {sub(/^## /, "# "); print; title_next=0; keep=1; next}
  /^英文题目暂译为：$/ {next}
  /^## 术语账本（写作过程使用，定稿时移出正文）$/ {exit}
  keep {print}
' "$script_dir/thesis_front_matter_chapter_1_draft_20261120.md" > "$temporary"

printf '\n\n' >> "$temporary"
awk '
  /^# 第2章 / {keep=1}
  /^## 写作核对项（定稿前移出正文）$/ {exit}
  keep {print}
' "$script_dir/thesis_chapter_2_literature_v2_20261120.md" >> "$temporary"

printf '\n\n' >> "$temporary"
awk '
  /^# 第3章 / {keep=1}
  /^## 本章参考文献占位$/ {exit}
  keep {print}
' "$script_dir/thesis_chapter_3_dynamic_model_draft_20261120.md" >> "$temporary"

printf '\n\n' >> "$temporary"
awk '
  /^# 第4章 / {keep=1}
  /^## 本章参考文献占位$/ {exit}
  keep {print}
' "$script_dir/thesis_chapter_4_dynamic_algorithm_draft_20261120.md" >> "$temporary"

printf '\n\n' >> "$temporary"
awk '
  /^# 第5章 / {keep=1}
  /^## 作者核对项（定稿前删除）$/ {exit}
  keep {print}
' "$script_dir/thesis_chapter_5_experiments_results_draft_20261120.md" >> "$temporary"

printf '\n\n' >> "$temporary"
awk '
  /^# 第6章 / {keep=1}
  /^## 作者核对项（定稿前删除）$/ {exit}
  keep {print}
' "$script_dir/thesis_chapter_6_discussion_conclusion_draft_20261120.md" >> "$temporary"

printf '\n\n# 参考文献\n\n' >> "$temporary"
awk '
  /^## 2\. 核心参考文献$/ {keep=1; next}
  /^## 3\. 年份与著录注意项$/ {exit}
  keep {print}
' "$script_dir/thesis_reference_master_20261120.md" >> "$temporary"

printf '\n\n# 附录：证据与复现索引\n\n' >> "$temporary"
awk '
  /^## 附录A / {keep=1}
  /^## 2\. 附录压缩原则$/ {exit}
  keep {print}
' "$script_dir/thesis_appendix_evidence_index_20261120.md" >> "$temporary"

mv "$temporary" "$output"
trap - EXIT
