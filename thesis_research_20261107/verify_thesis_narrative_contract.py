#!/usr/bin/env python3
"""Verify the thesis contribution hierarchy and non-defensive narrative contract."""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FILES = {
    "front": ROOT / "thesis_front_matter_chapter_1_draft_20261120.md",
    "literature": ROOT / "thesis_chapter_2_literature_v2_20261120.md",
    "model": ROOT / "thesis_chapter_3_dynamic_model_draft_20261120.md",
    "algorithm": ROOT / "thesis_chapter_4_dynamic_algorithm_draft_20261120.md",
    "experiment": ROOT / "thesis_chapter_5_experiments_results_draft_20261120.md",
    "conclusion": ROOT / "thesis_chapter_6_discussion_conclusion_draft_20261120.md",
    "appendix": ROOT / "thesis_appendix_evidence_index_20261120.md",
}


def main() -> None:
    text = {name: path.read_text(encoding="utf-8") for name, path in FILES.items()}
    full = "\n".join(text.values())
    checks = {
        "front_dynamic_focus": "全文的模型、算法和实验主线均围绕执行期动态后缀展开" in text["front"],
        "front_three_link_contribution": "本文的研究价值落在三个相互衔接的环节" in text["front"],
        "front_drl_boundary": "神经网络或强化学习不是动态主方法的组成部分" in text["front"],
        "literature_positive_contribution": "统一执行状态、可审计后缀邻域和机制层实验识别" in text["literature"],
        "literature_core_method": "本文的技术贡献是把成熟的移除—重插思想落实到" in text["literature"],
        "model_commitment_boundary": "已执行历史、当前不可撤销操作和柔性后缀三部分" in text["model"],
        "model_nonanticipativity": "未来订单和未来随机行驶时间不能作为" in text["model"],
        "algorithm_core_hierarchy": "D2-SP进一步允许移动至多一对同车旧未取订单" in text["algorithm"],
        "algorithm_pool_boundary": "D2-MP使用与D2-SP相同的事件内邻域" in text["algorithm"],
        "algorithm_positive_guarantee": "理论保证针对逐次提交的执行安全性与物理可行性" in text["algorithm"],
        "experiment_component_attribution": "组件结论则以D2-SP为核心算法动作" in text["experiment"],
        "experiment_fleet_background": "有限车队、多趟与硬4是共同实验条件" in text["experiment"],
        "conclusion_central_claim": "组件消融将新增能力的一部分归于同车旧未取订单的有界重排" in text["conclusion"],
        "conclusion_static_dynamic_method_boundary": "动态接单、后缀重排与提交由显式规则和组合搜索实现" in text["conclusion"],
    }

    forbidden_literals = {
        "project_log_voice": "本项目",
        "competing_story_voice": "不与动态后缀方法争夺论文主线",
        "self_negating_operator_claim": "也不把通用移除—重插算子本身作为创新",
        "self_negating_renaming_claim": "而不是建立在对某一通用算子的重新命名上",
        "self_negating_guarantee": "本文不声称有限邻域算法",
        "unsupported_first_claim": "本文首次提出",
        "unsupported_superiority": "显著优于",
        "unsupported_dominance": "全面优于",
        "unsupported_global_optimum": "获得全局最优解",
        "lab_notebook_voice": "实验流水账",
        "appendix_suggestion_placeholder": "建议内容：",
        "appendix_record_placeholder": "建议记录：",
    }
    for label, phrase in forbidden_literals.items():
        checks[f"forbid_{label}"] = phrase not in full
    checks["forbid_gap_filling_cliche"] = re.search(r"填补.{0,12}空白", full) is None

    failed = [label for label, passed in checks.items() if not passed]
    for label, passed in checks.items():
        print(f"{label}: {'PASS' if passed else 'FAIL'}")
    print(f"narrative_contract={'PASS' if not failed else 'FAIL'} checks={len(checks)}")
    if failed:
        raise SystemExit("failed checks: " + ", ".join(failed))


if __name__ == "__main__":
    main()
