"""Create provisional thesis figures from verified dynamic-routing artifacts.

The script never runs the simulator. It reads the archived analysis JSON files,
exports source tables, and creates vector plus high-resolution raster figures.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "figures_dynamic_thesis_v1"
FORMAL = HERE / "dynamic_factorial_confirmation_analysis_v1.json"
OPERATIONAL = HERE / "dynamic_operational_metrics_v1.json"

BLUE = "#0072B2"
VERMILLION = "#D55E00"
GREEN = "#009E73"
PURPLE = "#CC79A7"
BLACK = "#000000"
GRAY = "#777777"
LIGHT_GRAY = "#D9D9D9"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configure_matplotlib():
    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.0,
        "axes.labelsize": 8.0,
        "axes.titlesize": 8.5,
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.0,
        "legend.fontsize": 7.0,
        "hatch.linewidth": 0.45,
        "axes.linewidth": 0.7,
        "lines.linewidth": 1.2,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
    })


def export(fig, stem: str, provenance: dict):
    outputs = {}
    for suffix, options in {
        "pdf": {},
        "svg": {},
        "png": {"dpi": 600},
    }.items():
        path = OUTPUT / f"{stem}.{suffix}"
        fig.savefig(path, format=suffix, bbox_inches=None, facecolor="white", **options)
        if suffix == "png":
            with Image.open(path) as raster:
                dpi = raster.info.get("dpi", (600, 600))
                raster.convert("RGB").save(path, dpi=dpi)
        outputs[suffix] = {"path": path.name, "sha256": sha256(path)}
    manifest = {
        "figure": stem,
        "outputs": outputs,
        "provenance": provenance,
        "matplotlib_version": mpl.__version__,
        "publisher_profile": "provisional general manuscript figure; target journal pending",
    }
    manifest_path = OUTPUT / f"{stem}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def draw_node(ax, x, y, label, facecolor, edgecolor=BLACK, hatch=None, radius=0.045):
    circle = plt.Circle((x, y), radius, facecolor=facecolor, edgecolor=edgecolor,
                        linewidth=0.9, hatch=hatch, zorder=4)
    ax.add_patch(circle)
    ax.text(x, y, label, ha="center", va="center", fontsize=7, zorder=5)


def commitment_figure():
    fig, ax = plt.subplots(figsize=(170 / 25.4, 72 / 25.4), layout="constrained")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    y = 0.58
    xs = [0.08, 0.21, 0.36, 0.53, 0.68, 0.82, 0.94]
    labels = ["Depot", "P1", "D1", "P2", "D2", "P3", "D3"]
    colors = [LIGHT_GRAY, LIGHT_GRAY, LIGHT_GRAY, "#B3D9F2", "#B8E3D3", "#B8E3D3", "#B8E3D3"]
    for left, right in zip(xs[:-1], xs[1:]):
        if right <= xs[2]:
            color, style, width = GRAY, "-", 2.0
        elif right == xs[3]:
            color, style, width = BLUE, "-", 2.6
        else:
            color, style, width = GREEN, "--", 1.8
        ax.add_patch(FancyArrowPatch((left + 0.045, y), (right - 0.045, y),
                                     arrowstyle="-|>", mutation_scale=9,
                                     linewidth=width, linestyle=style,
                                     color=color, zorder=2))
    for x, label, color in zip(xs, labels, colors):
        draw_node(ax, x, y, label, color)

    ax.text(0.21, 0.76, "Executed prefix\nimmutable", color=GRAY,
            ha="center", va="center", weight="bold")
    ax.text(0.53, 0.76, "Actual next operation\nfrozen after departure", color=BLUE,
            ha="center", va="center", weight="bold")
    ax.text(0.79, 0.76, "Flexible suffix\nbounded reordering", color=GREEN,
            ha="center", va="center", weight="bold")

    # Incoming pickup-delivery pair; arrows show that insertion starts after P2.
    draw_node(ax, 0.65, 0.30, "Pnew", "#F3C5A8", edgecolor=VERMILLION, hatch="//")
    draw_node(ax, 0.86, 0.30, "Dnew", "#F3C5A8", edgecolor=VERMILLION, hatch="//")
    ax.add_patch(FancyArrowPatch((0.65 + 0.045, 0.30), (0.86 - 0.045, 0.30),
                                 arrowstyle="-|>", mutation_scale=9,
                                 linewidth=1.6, color=VERMILLION))
    ax.add_patch(FancyArrowPatch((0.58, 0.52), (0.64, 0.35),
                                 connectionstyle="arc3,rad=0.2", arrowstyle="-|>",
                                 mutation_scale=9, linewidth=1.2,
                                 color=VERMILLION, linestyle=":"))
    ax.text(0.76, 0.16, "New request can enter only after the frozen operation",
            ha="center", color=VERMILLION, fontsize=7.2)

    constraints = [
        "Trip completes >= 4 orders",
        "Picked orders stay on the same vehicle",
        "Return to depot + turnaround before reuse",
    ]
    x0 = 0.02
    for i, text in enumerate(constraints):
        width = [0.25, 0.31, 0.35][i]
        box = FancyBboxPatch((x0, 0.015), width, 0.075,
                             boxstyle="round,pad=0.01,rounding_size=0.01",
                             facecolor="white", edgecolor=BLACK, linewidth=0.7)
        ax.add_patch(box)
        ax.text(x0 + width / 2, 0.0525, text, ha="center", va="center", fontsize=6.5)
        x0 += width + 0.025

    ax.text(0.01, 0.96, "a", weight="bold", fontsize=10, va="top")
    return fig


def jitter(instance, layer_index, scale=0.12):
    digest = hashlib.sha256(f"{instance}:{layer_index}".encode()).digest()
    number = int.from_bytes(digest[:4], "big") / (2**32 - 1)
    return (number - 0.5) * 2 * scale


def result_figure(formal, operational):
    labels = ["F5/A15", "F5/A45", "F6/A15", "F6/A45"]
    strata = ["cap5_window15", "cap5_window45", "cap6_window15", "cap6_window45"]
    layer_keys = [(5, 15.0), (5, 45.0), (6, 15.0), (6, 45.0)]
    operational_comparisons = {
        (item["cap"], item["answer_window"]): item
        for item in operational["paired_comparisons"]
        if item["comparison"] == "D2-E_minus_D1-E"
    }
    rows = operational["row_metrics"]
    indexed = {(row["arm"], row["cap"], row["answer_window"], row["instance"]): row
               for row in rows}

    panel_specs = [
        ("Completed orders", "completed", "orders"),
        ("Total distance", "total_distance", "instance distance units"),
        ("Empty distance", "empty_distance", "instance distance units"),
        ("Distance per completed order", "distance_per_completed", "distance units / order"),
        ("Total delivery lateness", "total_delivery_lateness", "minutes"),
        ("Accepted-request response", "mean_accepted_response", "minutes"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(180 / 25.4, 118 / 25.4),
                             layout="constrained")
    source_rows = []
    for panel_index, (ax, (title, metric, unit)) in enumerate(zip(axes.flat, panel_specs)):
        for layer_index, ((cap, window), stratum) in enumerate(zip(layer_keys, strata)):
            if metric == "completed":
                summary = formal["strata"][stratum]["contrasts"]["d2e_minus_d1e"]
                values = [float(value) for value in summary["values"]]
                mean = float(summary["mean"])
                low, high = map(float, summary["bootstrap_95_ci"])
            else:
                values = []
                for instance in range(32):
                    left = indexed[("D2-E", cap, window, instance)]["metrics"][metric]
                    right = indexed[("D1-E", cap, window, instance)]["metrics"][metric]
                    values.append(float(left - right))
                outcome = operational_comparisons[(cap, window)]["outcomes"][metric]
                mean = float(outcome["mean_difference"])
                low, high = map(float, outcome["pointwise_95_percent_interval"])
            for instance, value in enumerate(values):
                ax.plot(layer_index + jitter(instance, layer_index), value,
                        marker="o", markersize=2.7, markerfacecolor="white",
                        markeredgecolor=GRAY, markeredgewidth=0.55,
                        linestyle="none", alpha=0.75, zorder=2)
                source_rows.append({"panel": metric, "cap": cap,
                                    "answer_window": window, "instance": instance,
                                    "d2_minus_d1": value})
            ax.errorbar(layer_index, mean,
                        yerr=np.array([[mean - low], [high - mean]]),
                        fmt="D", markersize=4.2, color=VERMILLION,
                        markerfacecolor=VERMILLION, markeredgecolor=BLACK,
                        markeredgewidth=0.4, capsize=2.4, linewidth=1.3,
                        zorder=4)
        ax.axhline(0, color=BLACK, linewidth=0.8, linestyle="--", zorder=1)
        ax.set_xticks(range(4), labels)
        ax.set_ylabel(f"D2-MP - D1 ({unit})")
        ax.set_title(title, loc="left", weight="bold")
        ax.grid(axis="y", color="#E6E6E6", linewidth=0.6, zorder=0)
        ax.spines[["top", "right"]].set_visible(False)
        ax.text(-0.20, 1.04, "abcdef"[panel_index], transform=ax.transAxes,
                weight="bold", fontsize=9, va="bottom")
    fig.legend(handles=[
        plt.Line2D([], [], marker="o", linestyle="none", markerfacecolor="white",
                   markeredgecolor=GRAY, markersize=4, label="Paired instance (n=32)"),
        plt.Line2D([], [], marker="D", linestyle="none", markerfacecolor=VERMILLION,
                   markeredgecolor=BLACK, markersize=4.5,
                   label="Mean and 95% instance-bootstrap interval"),
    ], loc="outside lower center", ncol=2, frameon=False)
    return fig, source_rows


def load_composition_figure(operational):
    arm_lookup = {(item["arm"], item["cap"], item["answer_window"]): item["means"]
                  for item in operational["arm_layer_means"]}
    arms = ["D0-E", "D1-E", "D2-E"]
    display = ["D0", "D1", "D2-MP"]
    categories = [
        ("empty_distance", "Empty", "#BDBDBD", "//"),
        ("passenger_only_distance", "Passenger only", BLUE, ".."),
        ("cargo_only_distance", "Cargo only", GREEN, "xx"),
        ("mixed_distance", "Passenger + cargo", VERMILLION, "\\\\"),
    ]
    fig, ax = plt.subplots(figsize=(120 / 25.4, 82 / 25.4), layout="constrained")
    bottoms = np.zeros(3)
    source_rows = []
    for key, label, color, hatch in categories:
        values = np.asarray([arm_lookup[(arm, 5, 45.0)][key] for arm in arms])
        ax.bar(display, values, bottom=bottoms, width=0.62, label=label,
               color=color, edgecolor=BLACK, linewidth=0.6, hatch=hatch)
        for arm, value in zip(arms, values):
            source_rows.append({"arm": arm, "component": key, "mean_distance": float(value)})
        bottoms += values
    for x, total in enumerate(bottoms):
        ax.text(x, total + 4, f"{total:.1f}", ha="center", va="bottom", fontsize=7)
    ax.set_ylim(0, max(bottoms) * 1.14)
    ax.set_ylabel("Mean executed distance (instance units)")
    ax.set_title("Load-state decomposition, F=5 and answer window=45 min",
                 loc="left", weight="bold")
    ax.grid(axis="y", color="#E6E6E6", linewidth=0.6, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    fig.legend(*ax.get_legend_handles_labels(), frameon=False, ncol=4,
               loc="outside lower center")
    ax.text(-0.13, 1.03, "a", transform=ax.transAxes,
            weight="bold", fontsize=9, va="bottom")
    return fig, source_rows


def write_csv(path, rows):
    if not rows:
        raise ValueError("cannot write empty source table")
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    configure_matplotlib()
    OUTPUT.mkdir(exist_ok=True)
    formal = json.loads(FORMAL.read_text())
    operational = json.loads(OPERATIONAL.read_text())

    fig = commitment_figure()
    commitment_manifest = export(fig, "figure_commitment_boundary", {
        "type": "conceptual schematic",
        "semantics": "executed prefix and actual next operation frozen; bounded suffix adjustable",
        "data": "no quantitative data",
    })
    plt.close(fig)

    fig, effect_rows = result_figure(formal, operational)
    effect_csv = OUTPUT / "figure_dynamic_effects_source.csv"
    write_csv(effect_csv, effect_rows)
    effects_manifest = export(fig, "figure_dynamic_effects", {
        "raw_data": [FORMAL.name, OPERATIONAL.name],
        "source_table": effect_csv.name,
        "transformations": "paired D2-MP minus D1 by common instance",
        "uncertainty": "95% percentile instance bootstrap; n=32 per layer",
        "jitter": "deterministic horizontal presentation jitter only; no y transformation",
        "missing_data": "none",
    })
    plt.close(fig)

    fig, load_rows = load_composition_figure(operational)
    load_csv = OUTPUT / "figure_load_composition_source.csv"
    write_csv(load_csv, load_rows)
    load_manifest = export(fig, "figure_load_composition", {
        "raw_data": OPERATIONAL.name,
        "source_table": load_csv.name,
        "transformations": "mean across 32 common instances in the primary F5/A45 layer",
        "distance_unit": "same raw distance unit as archived WTC instances",
        "missing_data": "none",
    })
    plt.close(fig)

    bundle = {
        "inputs": {FORMAL.name: sha256(FORMAL), OPERATIONAL.name: sha256(OPERATIONAL)},
        "figures": [commitment_manifest, effects_manifest, load_manifest],
        "source_tables": {effect_csv.name: sha256(effect_csv), load_csv.name: sha256(load_csv)},
    }
    bundle_path = OUTPUT / "figure_bundle_manifest.json"
    bundle_path.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "output": str(OUTPUT),
                      "bundle_sha256": sha256(bundle_path)}, indent=2))


if __name__ == "__main__":
    main()
