#!/usr/bin/env python3
"""Check the thesis data/code availability inventory without claiming public deposition."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
STATEMENT = ROOT / "thesis_data_code_availability_20261121.md"
ENVIRONMENT = ROOT / "thesis_revalidation_environment_20261121.yml"

MAIN = [
    "dynamic_factorial_confirmation_d0_earliest_v2",
    "dynamic_factorial_confirmation_d1_earliest_v2",
    "dynamic_factorial_confirmation_d2_earliest_v2",
    "dynamic_factorial_confirmation_d1_mdw_v2",
    "dynamic_factorial_confirmation_d2_mdw_v2",
]
COMPONENT = [
    "dynamic_d2_component_ablation_d1_sp_v1",
    "dynamic_d2_component_ablation_d2_sp_v2_corrected",
    "dynamic_d2_component_ablation_d2_mp2_v2_corrected",
    "dynamic_d2_component_ablation_d2_mp4_v2_corrected",
]
STOCHASTIC = [
    "dynamic_stochastic_confirmation_d1_m_v1",
    "dynamic_stochastic_confirmation_d2_m_v1",
    "dynamic_stochastic_confirmation_b10_m_v1",
    "dynamic_stochastic_confirmation_d1_h_v1",
    "dynamic_stochastic_confirmation_d2_h_v1",
    "dynamic_stochastic_confirmation_b10_h_v1",
    "dynamic_stochastic_confirmation_d1_c0_v1",
    "dynamic_stochastic_confirmation_d2_c0_v1",
    "dynamic_stochastic_confirmation_b10_c0_v1",
]
BUDGET = [
    *(f"dynamic_commitment_budget_external_b{value:02d}_v1" for value in range(0, 31, 5)),
    "dynamic_commitment_budget_external_inf_v1",
]


def complete_run(directory: Path) -> bool:
    required = {"cases.json", "cases.pt", "protocol.json", "rows.jsonl", "summary.json"}
    return directory.is_dir() and required.issubset({p.name for p in directory.iterdir()}) and (
        directory / "source_snapshot"
    ).is_dir()


def main() -> None:
    text = STATEMENT.read_text(encoding="utf-8")
    environment = ENVIRONMENT.read_text(encoding="utf-8")
    checks: dict[str, bool] = {}

    for family, names in {
        "main": MAIN,
        "component": COMPONENT,
        "stochastic": STOCHASTIC,
        "budget": BUDGET,
    }.items():
        checks[f"{family}_directory_count"] = all(complete_run(ROOT / name) for name in names)

    formal = json.loads((ROOT / "dynamic_factorial_confirmation_analysis_v1.json").read_text())
    component = json.loads((ROOT / "dynamic_d2_component_ablation_analysis_v1.json").read_text())
    stochastic = json.loads((ROOT / "dynamic_stochastic_confirmation_analysis_v1.json").read_text())
    budget = json.loads((ROOT / "dynamic_commitment_budget_external_analysis_v1.json").read_text())
    checks["formal_640"] = formal.get("independent_event_audit_rows") == 640
    checks["component_64"] = component.get("independently_audited_rows") == 64
    checks["stochastic_2880_plus_48"] = (
        stochastic["assertions"].get("all_2880_random_rows_included") is True
        and stochastic["assertions"].get("all_48_control_rows_included") is True
    )
    checks["budget_128"] = budget["assertions"].get("all_128_rows_included") is True

    required_files = [
        "dynamic_insertion_metrics_v1.json",
        "dynamic_operational_metrics_v1.json",
        "dynamic_d2_component_ablation_verification_v1.json",
        "dynamic_stochastic_confirmation_verification_v1.json",
        "dynamic_local_exact_coverage_validation_20261110.md",
        "dynamic_perfect_information_validation_result_20261110.md",
        "figures_dynamic_insertion_v1/figure_realtime_insertion_effects_source.csv",
        "figures_dynamic_thesis_v1/figure_dynamic_effects_source.csv",
        "figures_dynamic_thesis_v1/figure_load_composition_source.csv",
        "figures_dynamic_commitment_budget_v1/commitment_budget_frontier_summary_source.csv",
        "tables_dynamic_thesis_v1/table_bundle_manifest.json",
    ]
    checks["processed_and_source_data_exist"] = all((ROOT / name).is_file() for name in required_files)

    core_code = [
        "dynamic_events.py",
        "dynamic_suffix.py",
        "dynamic_pilot.py",
        "stochastic_travel.py",
        "audit_dynamic_events.py",
        "analyze_dynamic_factorial_confirmation.py",
        "analyze_dynamic_d2_component_ablation.py",
        "analyze_dynamic_stochastic_confirmation.py",
        "verify_dynamic_stochastic_confirmation.py",
        "plot_dynamic_thesis_figures.py",
    ]
    checks["core_code_exists"] = all((ROOT / name).is_file() for name in core_code)

    checks["synthetic_scope"] = "不包含真实乘客记录、个人定位轨迹" in text
    checks["no_fake_identifier"] = "不能虚构DOI、登录号" in text
    checks["public_route_unresolved"] = "公共仓库、永久标识符" in text and "尚待确定" in text
    checks["licence_risk"] = "不足以自动确定本论文新增代码" in text
    checks["environment_boundary"] = "不能追认为原始正式运行环境" in text
    checks["repository_template_placeholders"] = all(
        token in text for token in ("[REPOSITORY]", "[VERSION]", "[DOI OR PERSISTENT IDENTIFIER]")
    )
    checks["no_upon_request_antipattern"] = "可向通讯作者合理索取" not in text
    checks["revalidation_versions"] = all(
        token in environment
        for token in (
            "python=3.12.9",
            "numpy==1.26.4",
            "torch==2.6.0",
            "scipy==1.15.2",
            "matplotlib==3.10.0",
            "seaborn==0.13.2",
            "scikit-learn==1.6.1",
        )
    )

    failed = [label for label, passed in checks.items() if not passed]
    for label, passed in checks.items():
        print(f"{label}: {'PASS' if passed else 'FAIL'}")
    print(f"availability_contract={'PASS' if not failed else 'FAIL'} checks={len(checks)}")
    if failed:
        raise SystemExit("failed checks: " + ", ".join(failed))


if __name__ == "__main__":
    main()
