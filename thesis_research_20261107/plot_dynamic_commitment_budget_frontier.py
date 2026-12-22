"""Plot the externally validated commitment-budget frontier.

The script reads the archived analysis JSON only; it does not rerun or alter the
simulator.  It exports the plotted source data, an accessible description, and
PDF/SVG/600-dpi PNG versions with a provenance manifest.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE / "dynamic_commitment_budget_external_analysis_v1.json"
OUTPUT = HERE / "figures_dynamic_commitment_budget_v1"
ARMS = ["B0", "B5", "B10", "B15", "B20", "B25", "B30", "Binf"]
LABELS = ["0", "5", "10", "15", "20", "25", "30", r"$\infty$"]

BLUE = "#0072B2"
VERMILLION = "#D55E00"
BLACK = "#000000"
GRAY = "#777777"
LIGHT_GRAY = "#E6E6E6"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configure_matplotlib() -> None:
    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.0,
        "axes.labelsize": 8.0,
        "axes.titlesize": 8.5,
        "xtick.labelsize": 7.2,
        "ytick.labelsize": 7.2,
        "legend.fontsize": 7.0,
        "axes.linewidth": 0.7,
        "lines.linewidth": 1.25,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
    })


def jitter(instance: int, arm: str, width: float = 0.12) -> float:
    digest = hashlib.sha256(f"{arm}:{instance}".encode()).digest()
    fraction = int.from_bytes(digest[:4], "big") / (2**32 - 1)
    return (fraction - 0.5) * 2 * width


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_source_tables(analysis: dict) -> tuple[list[dict], list[dict]]:
    observations: list[dict] = []
    summaries: list[dict] = []
    for arm in ARMS:
        for item in analysis["per_instance"][arm]:
            observations.append({
                "arm": arm,
                "budget_minutes": analysis["arms"][arm]["budget_minutes"],
                "instance": item["instance"],
                "dynamic_completed": item["metrics"]["dynamic_completed"],
                "active_trip_insertions": item["metrics"]["active_trip_insertions"],
            })
        arm_data = analysis["arms"][arm]
        gate = analysis["external_transfer_gates"].get(arm, {})
        summaries.append({
            "arm": arm,
            "budget_minutes": arm_data["budget_minutes"],
            "mean_dynamic_completed": arm_data["means"]["dynamic_completed"],
            "mean_active_trip_insertions": arm_data["means"]["active_trip_insertions"],
            "delivery_positive_p95_minutes": arm_data["promise"]["delivery"]["positive_p95"],
            "delivery_positive_count": arm_data["promise"]["delivery"]["positive_count"],
            "delivery_realizations": arm_data["promise"]["delivery"]["realizations"],
            "delivery_above_allowed": arm_data["promise"]["delivery_above_allowed"],
            "passes_external_transfer_gate": gate.get("passes_external_transfer_gate", "not_applicable"),
        })
    return observations, summaries


def style_axis(ax: plt.Axes, panel: str) -> None:
    ax.grid(axis="y", color=LIGHT_GRAY, linewidth=0.6, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.text(-0.10, 1.03, panel, transform=ax.transAxes,
            weight="bold", fontsize=9.5, va="bottom")


def plot_instance_panel(
    ax: plt.Axes,
    analysis: dict,
    metric: str,
    ylabel: str,
    panel: str,
) -> None:
    x = np.arange(len(ARMS))
    means = []
    for arm_index, arm in enumerate(ARMS):
        values = [item["metrics"][metric] for item in analysis["per_instance"][arm]]
        means.append(float(np.mean(values)))
        for item, value in zip(analysis["per_instance"][arm], values):
            ax.plot(
                arm_index + jitter(item["instance"], arm), value,
                marker="o", markersize=2.8, linestyle="none",
                markerfacecolor="white", markeredgecolor=GRAY,
                markeredgewidth=0.55, alpha=0.78, zorder=2,
            )
    ax.plot(x, means, color=BLUE, marker="D", markersize=4.3,
            markeredgecolor=BLACK, markeredgewidth=0.35, zorder=4)
    ax.set_ylabel(ylabel)
    ax.set_xticks(x, LABELS)
    style_axis(ax, panel)


def make_figure(analysis: dict) -> plt.Figure:
    fig, axes = plt.subplots(
        3, 1, figsize=(120 / 25.4, 150 / 25.4), sharex=True,
        layout="constrained", height_ratios=[1, 1, 1.05],
    )
    plot_instance_panel(
        axes[0], analysis, "dynamic_completed",
        "Dynamic orders completed", "a",
    )
    plot_instance_panel(
        axes[1], analysis, "active_trip_insertions",
        "Active-trip insertions", "b",
    )

    x = np.arange(len(ARMS))
    p95 = [analysis["arms"][arm]["promise"]["delivery"]["positive_p95"] for arm in ARMS]
    budget = [analysis["arms"][arm]["budget_minutes"] for arm in ARMS[:-1]]
    axes[2].plot(
        x, p95, color=VERMILLION, marker="s", markersize=4.4,
        markeredgecolor=BLACK, markeredgewidth=0.35,
        label="P95 of positive delivery shifts (pooled services)", zorder=4,
    )
    axes[2].plot(
        x[:-1], budget, color=BLACK, linestyle="--", marker="^",
        markersize=3.8, markerfacecolor="white", label="Finite budget ceiling",
        zorder=3,
    )
    axes[2].annotate(
        "smallest passing budget\nin screen + external test",
        xy=(2, p95[2]), xytext=(3.25, 39.0),
        arrowprops={"arrowstyle": "->", "color": BLACK, "linewidth": 0.8},
        fontsize=6.8, ha="left", va="center",
    )
    axes[2].set_ylabel("Delivery-time shift (min)")
    axes[2].set_xlabel("Commitment budget B (min); discrete tested levels")
    axes[2].set_xticks(x, LABELS)
    axes[2].set_ylim(bottom=0)
    axes[2].legend(frameon=False, loc="upper left")
    style_axis(axes[2], "c")

    fig.legend(
        handles=[
            plt.Line2D([], [], marker="o", linestyle="none", markerfacecolor="white",
                       markeredgecolor=GRAY, markersize=4, label="Common instance (n=16)"),
            plt.Line2D([], [], marker="D", color=BLUE, markeredgecolor=BLACK,
                       markeredgewidth=0.35, markersize=4.5, label="Arithmetic mean"),
        ],
        loc="outside upper center", ncol=2, frameon=False,
    )
    return fig


def export(fig: plt.Figure, observations_path: Path, summary_path: Path) -> dict:
    outputs = {}
    for suffix, options in {
        "pdf": {},
        "svg": {},
        # 602 dpi clears the 600-effective-dpi screen after integer-pixel rounding
        # at the declared 120 mm final width.
        "png": {"dpi": 602},
    }.items():
        path = OUTPUT / f"commitment_budget_frontier_external_v1.{suffix}"
        fig.savefig(path, format=suffix, bbox_inches=None, facecolor="white", **options)
        if suffix == "png":
            with Image.open(path) as raster:
                dpi = raster.info.get("dpi", (600, 600))
                raster.convert("RGB").save(path, dpi=dpi)
        outputs[suffix] = {"path": path.name, "sha256": sha256(path)}

    manifest = {
        "figure": "commitment_budget_frontier_external_v1",
        "outputs": outputs,
        "source_artifacts": {
            "analysis": {"path": ANALYSIS.name, "sha256": sha256(ANALYSIS)},
            "instance_csv": {"path": observations_path.name, "sha256": sha256(observations_path)},
            "summary_csv": {"path": summary_path.name, "sha256": sha256(summary_path)},
        },
        "evidence": {
            "common_instances": 16,
            "tested_budget_levels_minutes": [0, 5, 10, 15, 20, 25, 30, "unbounded"],
            "top_panels": "all instance observations plus arithmetic mean; no interval shown",
            "bottom_panel": "positive delivery-shift P95 pooled across realized services within each arm",
            "missing_data": "none",
            "jitter": "deterministic SHA-256-based horizontal displacement; values unchanged",
            "line_semantics": "visual guide across discrete tested levels; not interpolation or monotonic fit",
        },
        "software": {"matplotlib": mpl.__version__, "numpy": np.__version__},
        "png_export_dpi": 602,
        "publisher_profile": "provisional general manuscript figure; target journal and phase pending",
    }
    manifest_path = OUTPUT / "commitment_budget_frontier_external_v1_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    return manifest


def main() -> None:
    configure_matplotlib()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    analysis = json.loads(ANALYSIS.read_text(encoding="utf-8"))
    if analysis.get("status") not in {"ok", "completed"}:
        raise RuntimeError("External analysis did not report a completed status")

    observations, summaries = build_source_tables(analysis)
    observations_path = OUTPUT / "commitment_budget_frontier_instance_source.csv"
    summary_path = OUTPUT / "commitment_budget_frontier_summary_source.csv"
    write_csv(
        observations_path, observations,
        ["arm", "budget_minutes", "instance", "dynamic_completed", "active_trip_insertions"],
    )
    write_csv(
        summary_path, summaries,
        [
            "arm", "budget_minutes", "mean_dynamic_completed", "mean_active_trip_insertions",
            "delivery_positive_p95_minutes", "delivery_positive_count", "delivery_realizations",
            "delivery_above_allowed", "passes_external_transfer_gate",
        ],
    )

    description = (
        "Three-panel commitment-budget frontier over 16 common external instances. "
        "Dynamic completions and active-trip insertions rise sharply from B=0 to B=10, "
        "then fluctuate without a monotonic pattern and remain near the unbounded endpoint. "
        "The pooled P95 of positive delivery-time shifts tracks just below each finite budget; "
        "all finite arms have zero over-budget realizations. B=10 is annotated as the smallest "
        "budget passing the predeclared gate in both screening and external tests, not as a "
        "globally optimal budget."
    )
    (OUTPUT / "commitment_budget_frontier_external_v1_alt_text.txt").write_text(description + "\n")

    fig = make_figure(analysis)
    manifest = export(fig, observations_path, summary_path)
    plt.close(fig)
    print(json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
