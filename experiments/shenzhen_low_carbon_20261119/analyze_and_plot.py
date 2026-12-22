#!/usr/bin/env python3
"""Analyse the frozen Shenzhen low-carbon counterfactual and draw paper figures.

The independent statistical unit is one of the 128 frozen road-network scenarios.
Neural-model seeds are averaged *within* scenario before paired inference.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ROAD = ROOT / "experiments" / "shenzhen_real_road_20261112"
MODEL_SEEDS = (1234, 4321, 8765)
BOOTSTRAP_SEED = 20261119
BOOTSTRAP_DRAWS = 10_000
GRID_GUANGDONG = 0.4419  # kg CO2 / kWh, MEE 2023 location-based factor
GRID_OPERATIONAL = (0.4042, 0.4419, 0.5306, 0.6096)
CARGO_INTENSITIES = (0.158, 0.18, 0.25, 0.30, 0.40)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def mean_ci(values: np.ndarray, rng: np.random.Generator) -> dict:
    values = np.asarray(values, dtype=float)
    draws = values[rng.integers(0, len(values), size=(BOOTSTRAP_DRAWS, len(values)))].mean(axis=1)
    return {
        "mean": float(values.mean()),
        "ci95_low": float(np.quantile(draws, 0.025)),
        "ci95_high": float(np.quantile(draws, 0.975)),
        "sd": float(values.std(ddof=1)),
        "n": int(len(values)),
    }


def load_shared(index: int) -> dict:
    records = []
    for seed in MODEL_SEEDS:
        path = ROAD / f"road_native_formal_test_v1_neural_lns3s_model{seed}_search1234" / f"instance_{index:03d}.json"
        data = json.loads(path.read_text())
        result = data["neural_lns"]
        if not result["audit"]["valid"]:
            raise AssertionError(f"Invalid shared route audit: {path}")
        records.append(result["cost"])
    keys = ("energy", "distance", "completed", "vehicles", "objective", "raw_cost")
    return {key: float(np.mean([record[key] for record in records])) for key in keys}


def load_algorithms(index: int) -> dict:
    neural_records, hybrid_records = [], []
    for seed in MODEL_SEEDS:
        path = ROAD / f"road_native_formal_test_v1_neural_lns3s_model{seed}_search1234" / f"instance_{index:03d}.json"
        data = json.loads(path.read_text())
        if not data["neural"]["audit"]["valid"] or not data["neural_lns"]["audit"]["valid"]:
            raise AssertionError(f"Invalid algorithm audit: {path}")
        neural_records.append(data["neural"]["cost"])
        hybrid_records.append(data["neural_lns"]["cost"])
    control_path = ROAD / "road_native_formal_test_v1_controls_lns3s_seed1234" / f"instance_{index:03d}.json"
    control = json.loads(control_path.read_text())
    if not control["insertion"]["audit"]["valid"] or not control["lns"]["audit"]["valid"]:
        raise AssertionError(f"Invalid control audit: {control_path}")

    def avg(records: list[dict]) -> dict:
        return {key: float(np.mean([item[key] for item in records])) for key in ("energy", "distance", "completed", "vehicles")}

    return {
        "神经构造": avg(neural_records),
        "神经构造+LNS": avg(hybrid_records),
        "严格插入": avg([control["insertion"]["cost"]]),
        "严格插入+LNS": avg([control["lns"]["cost"]]),
    }


def save_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    fields = fields or list(rows[0])
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def configure_plotting() -> None:
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def save_figure(fig: plt.Figure, stem: Path) -> list[str]:
    outputs = []
    for suffix, kwargs in ((".png", {"dpi": 400}), (".pdf", {}), (".svg", {})):
        path = stem.with_suffix(suffix)
        fig.savefig(path, bbox_inches="tight", facecolor="white", **kwargs)
        outputs.append(str(path.relative_to(ROOT)))
    plt.close(fig)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--counterfactual", type=Path, default=HERE / "results_v1" / "report.json")
    parser.add_argument("--output", type=Path, default=HERE / "analysis_v3")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite {args.output}")
    args.output.mkdir(parents=True)
    figure_dir = args.output / "figures"
    figure_dir.mkdir()

    report = json.loads(args.counterfactual.read_text())
    if report["status"] != "completed" or len(report["rows"]) != 128:
        raise ValueError("Formal counterfactual must contain 128 completed scenarios")
    if not report["hard_four_applied_to_both_subproblems"]:
        raise ValueError("Hard-four constraint missing from counterfactual")

    instance_rows: list[dict] = []
    algorithms = {name: [] for name in ("神经构造", "神经构造+LNS", "严格插入", "严格插入+LNS")}
    for record in report["rows"]:
        i = int(record["test_index"])
        p = record["passenger_only"]["lns"]
        c = record["cargo_only"]["lns"]
        if not p["audit"]["valid"] or not c["audit"]["valid"]:
            raise AssertionError(f"Invalid separated audit at scenario {i}")
        shared = load_shared(i)
        separated_energy = p["cost"]["energy"] + c["cost"]["energy"]
        separated_vkt = p["cost"]["distance"] + c["cost"]["distance"]
        separated_dispatches = p["cost"]["vehicles"] + c["cost"]["vehicles"]
        separated_completed = p["cost"]["completed"] + c["cost"]["completed"]
        row = {
            "scenario": i,
            "passenger_orders": record["passenger_orders"],
            "cargo_orders": record["cargo_orders"],
            "separate_passenger_vkt_km": p["cost"]["distance"],
            "separate_cargo_vkt_km": c["cost"]["distance"],
            "separate_total_vkt_km": separated_vkt,
            "shared_vkt_km": shared["distance"],
            "vkt_saved_km": separated_vkt - shared["distance"],
            "separate_passenger_energy_kwh": p["cost"]["energy"],
            "separate_cargo_energy_kwh": c["cost"]["energy"],
            "separate_total_energy_kwh": separated_energy,
            "shared_energy_kwh": shared["energy"],
            "energy_saved_kwh": separated_energy - shared["energy"],
            "separate_dispatches": separated_dispatches,
            "separate_passenger_dispatches": p["cost"]["vehicles"],
            "separate_cargo_dispatches": c["cost"]["vehicles"],
            "shared_dispatches": shared["vehicles"],
            "dispatches_avoided": separated_dispatches - shared["vehicles"],
            "cargo_van_dispatch_equivalents": c["cost"]["vehicles"],
            "separate_completed": separated_completed,
            "shared_completed": shared["completed"],
            "separate_service_rate": separated_completed / 50.0,
            "shared_service_rate": shared["completed"] / 50.0,
            "separate_energy_per_completed": separated_energy / separated_completed,
            "shared_energy_per_completed": shared["energy"] / shared["completed"],
            "separate_co2_kg": separated_energy * GRID_GUANGDONG,
            "shared_co2_kg": shared["energy"] * GRID_GUANGDONG,
            "co2_avoided_kg": (separated_energy - shared["energy"]) * GRID_GUANGDONG,
        }
        instance_rows.append(row)
        for name, values in load_algorithms(i).items():
            algorithms[name].append(values)

    save_csv(args.output / "instance_metrics.csv", instance_rows)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    metric_keys = [
        "separate_total_vkt_km", "shared_vkt_km", "vkt_saved_km",
        "separate_total_energy_kwh", "shared_energy_kwh", "energy_saved_kwh",
        "separate_dispatches", "shared_dispatches", "dispatches_avoided",
        "cargo_van_dispatch_equivalents", "separate_completed", "shared_completed",
        "separate_service_rate", "shared_service_rate", "separate_energy_per_completed",
        "shared_energy_per_completed", "separate_co2_kg", "shared_co2_kg", "co2_avoided_kg",
    ]
    statistics = {key: mean_ci(np.array([row[key] for row in instance_rows]), rng) for key in metric_keys}
    statistics["energy_reduction_percent_ratio_of_means"] = 100.0 * statistics["energy_saved_kwh"]["mean"] / statistics["separate_total_energy_kwh"]["mean"]
    statistics["vkt_reduction_percent_ratio_of_means"] = 100.0 * statistics["vkt_saved_km"]["mean"] / statistics["separate_total_vkt_km"]["mean"]

    # Fixed-route sensitivity: scale only the cargo-only traction-energy intensity.
    sensitivity_rows = []
    p_energy = np.array([row["separate_passenger_energy_kwh"] for row in instance_rows])
    c_energy = np.array([row["separate_cargo_energy_kwh"] for row in instance_rows])
    shared_energy = np.array([row["shared_energy_kwh"] for row in instance_rows])
    # Ratio-of-means threshold at which separated and shared traction energy are equal.
    break_even = 0.18 * (shared_energy.mean() - p_energy.mean()) / c_energy.mean()
    threshold_indices = rng.integers(0, len(instance_rows), size=(BOOTSTRAP_DRAWS, len(instance_rows)))
    threshold_draws = 0.18 * (
        shared_energy[threshold_indices].mean(axis=1) - p_energy[threshold_indices].mean(axis=1)
    ) / c_energy[threshold_indices].mean(axis=1)
    statistics["cargo_intensity_break_even_kwh_per_km"] = {
        "mean": float(break_even),
        "ci95_low": float(np.quantile(threshold_draws, 0.025)),
        "ci95_high": float(np.quantile(threshold_draws, 0.975)),
        "n": 128,
        "definition": "ratio-of-means fixed-route cargo base intensity yielding zero mean traction-energy difference",
    }
    for intensity in CARGO_INTENSITIES:
        adjusted_separate = p_energy + c_energy * intensity / 0.18
        delta_energy = adjusted_separate - shared_energy
        for grid in GRID_OPERATIONAL:
            ci = mean_ci(delta_energy * grid, rng)
            sensitivity_rows.append({
                "cargo_base_intensity_kwh_per_km": intensity,
                "grid_factor_kgco2_per_kwh": grid,
                "avoided_co2_mean_kg_per_scenario": ci["mean"],
                "ci95_low": ci["ci95_low"],
                "ci95_high": ci["ci95_high"],
                "negative_scenarios": int(np.sum(delta_energy * grid < 0)),
                "n": 128,
            })
    save_csv(args.output / "sensitivity_fixed_route.csv", sensitivity_rows)

    # Algorithm table, with scenario as the independent unit.
    algorithm_rows = []
    algorithm_stats = {}
    for name, records in algorithms.items():
        algorithm_stats[name] = {}
        for key in ("energy", "distance", "completed", "vehicles"):
            values = np.array([record[key] for record in records])
            algorithm_stats[name][key] = mean_ci(values, rng)
        algorithm_rows.append({
            "method": name,
            "energy_kwh_mean": algorithm_stats[name]["energy"]["mean"],
            "energy_ci95_low": algorithm_stats[name]["energy"]["ci95_low"],
            "energy_ci95_high": algorithm_stats[name]["energy"]["ci95_high"],
            "vkt_km_mean": algorithm_stats[name]["distance"]["mean"],
            "completed_mean": algorithm_stats[name]["completed"]["mean"],
            "service_rate_percent": 2.0 * algorithm_stats[name]["completed"]["mean"],
            "dispatches_mean": algorithm_stats[name]["vehicles"]["mean"],
        })
    save_csv(args.output / "algorithm_energy_service.csv", algorithm_rows)

    configure_plotting()
    blue, orange, green, purple, grey = "#0072B2", "#E69F00", "#009E73", "#CC79A7", "#666666"

    # Figure 1: the central low-carbon result, with service parity visible in panel C.
    fig, axes = plt.subplots(1, 3, figsize=(10.2, 3.25))
    means = lambda key: statistics[key]["mean"]
    p_vkt = np.mean([r["separate_passenger_vkt_km"] for r in instance_rows])
    c_vkt = np.mean([r["separate_cargo_vkt_km"] for r in instance_rows])
    axes[0].bar(0, p_vkt, color=blue)
    axes[0].bar(0, c_vkt, bottom=p_vkt, color=orange, hatch="///")
    axes[0].bar(1, means("shared_vkt_km"), color=green)
    axes[0].set_xticks([0, 1], ["分开运营", "共享运营"])
    axes[0].set_ylabel("场景平均车辆公里 / km")
    axes[0].set_title("(a) 道路行驶量")
    axes[0].text(0, p_vkt / 2, "客运专用", ha="center", va="center", color="white", fontsize=8)
    axes[0].text(0, p_vkt + c_vkt / 2, "货运专用", ha="center", va="center", fontsize=8)
    axes[0].text(1, means("shared_vkt_km") / 2, "客货共享", ha="center", va="center", color="white", fontsize=8)
    axes[0].text(0.5, max(p_vkt + c_vkt, means("shared_vkt_km")) + 5,
                 f"减少 {means('vkt_saved_km'):.1f} km（{statistics['vkt_reduction_percent_ratio_of_means']:.1f}%）",
                 ha="center", va="bottom", fontsize=8)

    p_e = np.mean([r["separate_passenger_energy_kwh"] for r in instance_rows])
    c_e = np.mean([r["separate_cargo_energy_kwh"] for r in instance_rows])
    axes[1].bar(0, p_e, color=blue)
    axes[1].bar(0, c_e, bottom=p_e, color=orange, hatch="///")
    axes[1].bar(1, means("shared_energy_kwh"), color=green)
    axes[1].set_xticks([0, 1], ["分开运营", "共享运营"])
    axes[1].set_ylabel("场景平均牵引用电 / kWh")
    axes[1].set_title("(b) 用电与间接排放")
    for x, key in ((0, "separate_co2_kg"), (1, "shared_co2_kg")):
        y = means("separate_total_energy_kwh") if x == 0 else means("shared_energy_kwh")
        axes[1].text(x, y + 1.2, f"{means(key):.1f} kg CO$_2$", ha="center", va="bottom", fontsize=8)

    dispatches = [means("separate_dispatches"), means("shared_dispatches")]
    x = np.arange(2)
    axes[2].bar(x, dispatches, color=[grey, green], alpha=0.9)
    axes[2].set_xticks(x, ["分开运营", "共享运营"])
    axes[2].set_ylabel("场景平均派遣车次")
    axes[2].set_title("(c) 运力占用（柱顶为服务率）")
    for xx, dispatch, service in zip(x, dispatches, [100 * means("separate_service_rate"), 100 * means("shared_service_rate")]):
        axes[2].text(xx, dispatch / 2, f"{dispatch:.2f} 车次", ha="center", va="center", color="white", fontsize=8)
        axes[2].text(xx, dispatch + 0.12, f"服务率 {service:.2f}%", ha="center", va="bottom", fontsize=8)
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#DDDDDD", linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)
    fig.subplots_adjust(wspace=0.38)
    fig1 = save_figure(fig, figure_dir / "fig_low_carbon_counterfactual_v1")

    # Figure 2: sensitivity over plausible electric-van intensities and official factors.
    matrix = np.empty((len(CARGO_INTENSITIES), len(GRID_OPERATIONAL)))
    for iy, intensity in enumerate(CARGO_INTENSITIES):
        for ix, grid in enumerate(GRID_OPERATIONAL):
            matrix[iy, ix] = next(row["avoided_co2_mean_kg_per_scenario"] for row in sensitivity_rows if row["cargo_base_intensity_kwh_per_km"] == intensity and row["grid_factor_kgco2_per_kwh"] == grid)
    fig, ax = plt.subplots(figsize=(5.4, 3.6))
    norm = mpl.colors.TwoSlopeNorm(vmin=float(matrix.min()), vcenter=0.0, vmax=float(matrix.max()))
    image = ax.imshow(matrix, cmap="RdYlBu", norm=norm, aspect="auto")
    for iy in range(matrix.shape[0]):
        for ix in range(matrix.shape[1]):
            rgba = image.cmap(image.norm(matrix[iy, ix]))
            luminance = 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]
            color = "white" if luminance < 0.48 else "black"
            ax.text(ix, iy, f"{matrix[iy, ix]:+.1f}", ha="center", va="center", color=color, fontsize=8)
    ax.set_xticks(range(len(GRID_OPERATIONAL)), [f"{v:.4f}" for v in GRID_OPERATIONAL])
    ax.set_yticks(range(len(CARGO_INTENSITIES)), [f"{v:.3f}" for v in CARGO_INTENSITIES])
    ax.set_xlabel("电力排放因子 / kg CO$_2$·kWh$^{-1}$")
    ax.set_ylabel("货运车辆基准能耗强度 / kWh·km$^{-1}$")
    ax.set_title(f"固定路线情景下的场景平均减排量 / kg CO$_2$\n货运能耗盈亏平衡点：{break_even:.3f} kWh/km")
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((0.5, 0.5), 1, 1, fill=False, edgecolor="#D55E00", linewidth=2.2))
    ax.text(1, 1.38, "主分析", color="#D55E00", ha="center", va="center", fontsize=8, fontweight="bold")
    cbar = fig.colorbar(image, ax=ax, pad=0.02)
    cbar.set_label("减排量 / kg CO$_2$")
    fig2 = save_figure(fig, figure_dir / "fig_low_carbon_sensitivity_v1")

    # Figure 3: energy-service trade-off of the existing algorithm experiment.
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    colors = [purple, green, blue, orange]
    markers = ["o", "D", "s", "^"]
    for (name, stats), color, marker in zip(algorithm_stats.items(), colors, markers):
        x_mean = 2.0 * stats["completed"]["mean"]
        x_low = 2.0 * stats["completed"]["ci95_low"]
        x_high = 2.0 * stats["completed"]["ci95_high"]
        y_mean = stats["energy"]["mean"]
        ax.errorbar(x_mean, y_mean,
                    xerr=np.array([[x_mean - x_low], [x_high - x_mean]]),
                    yerr=np.array([[y_mean - stats["energy"]["ci95_low"]], [stats["energy"]["ci95_high"] - y_mean]]),
                    fmt=marker, color=color, capsize=3, markersize=7, label=name)
    ax.set_xlabel("订单完成率 / %")
    ax.set_ylabel("场景平均牵引用电 / kWh")
    ax.set_title("求解质量—能源消耗权衡（95% bootstrap CI）")
    ax.grid(color="#DDDDDD", linewidth=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="best")
    fig3 = save_figure(fig, figure_dir / "fig_algorithm_energy_service_v1")

    summary_rows = []
    for key in metric_keys:
        summary_rows.append({"metric": key, **statistics[key]})
    save_csv(args.output / "summary_bootstrap.csv", summary_rows)

    result = {
        "status": "completed",
        "interpretation": "scenario-estimated traction electricity and location-based operational indirect CO2; not observed fleet emissions",
        "independent_unit": "frozen Shenzhen road-network scenario",
        "n": 128,
        "neural_seed_handling": "average three locked training seeds within scenario before paired inference",
        "bootstrap": {"draws": BOOTSTRAP_DRAWS, "seed": BOOTSTRAP_SEED, "interval": "percentile 95% paired by scenario"},
        "grid_factor_main": {"value": GRID_GUANGDONG, "unit": "kg CO2/kWh", "scope": "Guangdong 2023 location-based"},
        "counterfactual_sha256": digest(args.counterfactual),
        "statistics": statistics,
        "algorithm_statistics": algorithm_stats,
        "figures": fig1 + fig2 + fig3,
    }
    (args.output / "analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))

    md = f"""# 深圳道路情景低碳分析结果（v3）

## 核心结果

在128个冻结深圳路网N50场景中，共享方案相对客货分开运营的场景平均结果为：

- VKT：{means('separate_total_vkt_km'):.2f} → {means('shared_vkt_km'):.2f} km，减少 {means('vkt_saved_km'):.2f} km（{statistics['vkt_reduction_percent_ratio_of_means']:.2f}%；绝对差95% CI [{statistics['vkt_saved_km']['ci95_low']:.2f}, {statistics['vkt_saved_km']['ci95_high']:.2f}]）。
- 牵引用电：{means('separate_total_energy_kwh'):.2f} → {means('shared_energy_kwh'):.2f} kWh，减少 {means('energy_saved_kwh'):.2f} kWh（{statistics['energy_reduction_percent_ratio_of_means']:.2f}%；95% CI [{statistics['energy_saved_kwh']['ci95_low']:.2f}, {statistics['energy_saved_kwh']['ci95_high']:.2f}]）。
- 广东位置法运营间接CO2：{means('separate_co2_kg'):.2f} → {means('shared_co2_kg'):.2f} kg，减少 {means('co2_avoided_kg'):.2f} kg/场景（95% CI [{statistics['co2_avoided_kg']['ci95_low']:.2f}, {statistics['co2_avoided_kg']['ci95_high']:.2f}]）。
- 完成订单：分开运营 {means('separate_completed'):.3f}/50，共享运营 {means('shared_completed'):.3f}/50。
- 货运专用派遣替代量：分开运营需要 {means('cargo_van_dispatch_equivalents'):.2f} 个货运派遣车次/场景。该指标是“派遣车次等价量”，不是永久减少的物理车辆数。

## 关键机制：车型能效阈值

固定路线敏感性给出的货运车辆基准能耗盈亏平衡点为 {break_even:.3f} kWh/km（95% bootstrap CI [{statistics['cargo_intensity_break_even_kwh_per_km']['ci95_low']:.3f}, {statistics['cargo_intensity_break_even_kwh_per_km']['ci95_high']:.3f}]）。当独立货运车辆能耗高于该阈值，共享方案平均减少牵引用电；若采用能耗低于该阈值的高效小型货车，分开运营可能具有更低的牵引用电。因此，低碳效益来自“减少重复行驶”与“车型能效差异”的共同作用，不应表述为无条件减排。

## 统计口径

- 独立统计单元为场景，不把同一场景中的订单当作独立重复。
- 三个神经训练种子先在场景内求均值，再进行场景配对bootstrap（10,000次）。
- 分开运营的客运和货运子问题各获得3 s LNS，总搜索预算6 s；共享方案获得3 s，因此计算预算偏向分开运营。
- 主分析采用相同电动车能耗模型以隔离运力共享效应；敏感性分析只在固定路线下缩放货运车辆能耗强度。

## 论文表述边界

这些结果是基于真实深圳道路网络与半合成订单的情景估算，支持“共享组织具有降低重复VKT、牵引用电和位置法运营间接排放的潜力”。不得表述为深圳实际运营已经实现的观测减排，也不得把派遣车次直接写成永久车辆保有量下降。
"""
    (args.output / "RESULTS.md").write_text(md)
    manifest = {
        "files": {str(path.relative_to(args.output)): digest(path) for path in sorted(args.output.rglob("*")) if path.is_file()},
        "alt_text": {
            "fig_low_carbon_counterfactual_v1": "Three panels compare separated passenger and freight operations with shared operations in mean VKT, traction electricity and CO2, service rate, and dispatches across 128 Shenzhen road scenarios.",
            "fig_low_carbon_sensitivity_v1": "Heatmap of mean avoided operational CO2 under five cargo-van energy intensities and four official electricity emission factors.",
            "fig_algorithm_energy_service_v1": "Scatter plot with bootstrap confidence intervals showing service-rate and electricity-use trade-offs for four construction and LNS methods.",
        },
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(json.dumps({"status": "completed", "output": str(args.output), "energy_saved_kwh": means("energy_saved_kwh"), "co2_avoided_kg": means("co2_avoided_kg")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
