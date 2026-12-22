#!/usr/bin/env python3
"""Verify the statistical-reporting contract of thesis Chapter 5."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CHAPTER = ROOT / "thesis_chapter_5_experiments_results_draft_20261120.md"
FRONT = ROOT / "thesis_front_matter_chapter_1_draft_20261120.md"
CONCLUSION = ROOT / "thesis_chapter_6_discussion_conclusion_draft_20261120.md"


def load(name: str):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def require(text: str, label: str, fragment: str, results: list[tuple[str, bool]]) -> None:
    results.append((label, fragment in text))


def main() -> None:
    text = CHAPTER.read_text(encoding="utf-8")
    front = FRONT.read_text(encoding="utf-8")
    conclusion = CONCLUSION.read_text(encoding="utf-8")
    formal = load("dynamic_factorial_confirmation_analysis_v1.json")
    insertion = load("dynamic_insertion_metrics_v1.json")
    component = load("dynamic_d2_component_ablation_analysis_v1.json")
    stochastic = load("dynamic_stochastic_confirmation_analysis_v1.json")
    results: list[tuple[str, bool]] = []

    # Design and estimand declarations.
    require(text, "deterministic_unit", "一个完整N50实例作为独立分析单位", results)
    require(text, "stochastic_unit", "随机交通的独立单位仍为16个实例，而不是480个实例—交通组合", results)
    require(text, "two_level_bootstrap", "先重采样实例，再在每个抽中实例内重采样30个交通复制", results)
    require(text, "primary_boundary", "只有5辆、45分钟下D2-MP-E−D1-SP-E承担预先冻结的确认性解释", results)
    require(text, "multiplicity_boundary", "未作家族错误率校正的点态描述性区间", results)
    require(text, "all_instances", "全部预定实例均进入分析", results)
    require(text, "pairing_control", "共同随机数的配对设计控制", results)

    # Primary formal contrast and event-derived mechanism outcomes.
    primary = formal["strata"]["cap5_window45"]["contrasts"]["d2e_minus_d1e"]
    results.append(("primary_mean", abs(primary["mean"] - 1.15625) < 1e-12))
    results.append(("primary_ci", primary["bootstrap_95_ci"] == [0.59375, 1.75]))
    results.append(("primary_wtl", [primary["wins"], primary["ties"], primary["losses"]] == [22, 5, 5]))
    require(text, "primary_rendered", "1.156个动态订单`[0.594,1.750]`，实例级胜/平/负为22/5/5", results)

    main_pair = next(
        item for item in insertion["paired_comparisons"]
        if item["cap"] == 5 and item["answer_window"] == 45
        and item["comparison"] == "D2-E_minus_D1-E"
    )
    active = main_pair["outcomes"]["active_trip_insertions"]
    results.append(("active_wtl", active["positive_zero_negative"] == [25, 5, 2]))
    require(text, "active_rendered", "多1.469次活动插单`[0.969,1.969]`，胜/平/负为25/5/2", results)

    # Component attribution.
    resequence = component["contrasts"]["D2_SP_minus_D1_SP"]
    pool = component["contrasts"]["D2_MP4_minus_D2_SP"]
    results.append(("resequence_dynamic_wtl", resequence["dynamic_completed"]["positive_zero_negative"] == [8, 6, 2]))
    results.append(("resequence_active_wtl", resequence["active_trip_insertions"]["positive_zero_negative"] == [7, 7, 2]))
    results.append(("pool_dynamic_wtl", pool["dynamic_completed"]["positive_zero_negative"] == [5, 9, 2]))
    require(text, "component_provenance", "事件重建复用已在主实验中验证的`reconstruct`辅助函数", results)

    # Random-traffic hierarchy and instance-level directions.
    expected = {
        ("M", "active_trip_insertions"): [11, 1, 4],
        ("M", "travelling_insertions"): [11, 1, 4],
        ("M", "dynamic_completed"): [11, 1, 4],
        ("M", "empty_distance"): [5, 0, 11],
        ("M", "distance_per_completed"): [3, 0, 13],
        ("H", "active_trip_insertions"): [14, 0, 2],
        ("H", "travelling_insertions"): [13, 0, 3],
        ("H", "dynamic_completed"): [14, 0, 2],
        ("H", "empty_distance"): [5, 0, 11],
        ("H", "distance_per_completed"): [0, 0, 16],
    }
    for key, value in expected.items():
        level, metric = key
        observed = stochastic["paired_d2_minus_d1"][level][metric]["instance_positive_zero_negative"]
        results.append((f"stochastic_{level}_{metric}_direction", observed == value))
    require(text, "stochastic_n", "n=16\\)个独立实例，每实例每等级30个共同交通复制", results)
    require(text, "stochastic_direction_header", "实例差正/零/负", results)

    # Figure-statistics and reproducibility disclosures.
    require(text, "fig1_n", "每层均含32个共同实例", results)
    require(text, "fig3_no_inferential_bars", "本图不绘制推断区间", results)
    require(text, "fig4_pooled_records", "不把同一实例内的多条服务记录当作独立推断样本", results)
    require(text, "legacy_scope_disclosed", "Exploratory mechanism pilot", results)
    require(text, "environment_limit", "原始正式运行未单独保存解释器和依赖版本锁文件", results)
    results.append(("no_significance_overclaim", "显著" not in text))

    # Abstract/conclusion must carry the same primary uncertainty and mechanism boundary.
    require(front, "abstract_primary_ci", "1.156个动态完成订单`[0.594,1.750]`", results)
    require(front, "abstract_primary_wtl", "动态完成的实例级胜/平/负为22/5/5", results)
    require(front, "english_abstract_primary_ci", "1.156 requests (`[0.594, 1.750]`; instance-level wins/ties/losses 22/5/5)", results)
    require(conclusion, "conclusion_primary_ci", "1.156个动态订单`[0.594,1.750]`", results)
    require(conclusion, "conclusion_component_ci", "0.625个动态完成订单`[0.125,1.125]`", results)
    require(conclusion, "conclusion_pool_boundary", "两项胜/平/负均为5/9/2", results)

    failed = [label for label, passed in results if not passed]
    for label, passed in results:
        print(f"{label}: {'PASS' if passed else 'FAIL'}")
    print(f"statistics_contract={'PASS' if not failed else 'FAIL'} checks={len(results)}")
    if failed:
        raise SystemExit("failed checks: " + ", ".join(failed))


if __name__ == "__main__":
    main()
