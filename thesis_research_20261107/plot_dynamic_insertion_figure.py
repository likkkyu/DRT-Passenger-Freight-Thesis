"""Plot thesis-ready evidence that dynamic requests enter active trips."""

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
SOURCE = HERE / "dynamic_insertion_metrics_v1.json"
OUTPUT = HERE / "figures_dynamic_insertion_v1"
STEM = "figure_realtime_insertion"

COLORS = {
    "depot": "#0072B2",
    "active": "#D55E00",
    "rejected": "#777777",
    "raw": "#666666",
    "mean": "#D55E00",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    if not all(data["assertions"].values()) or data["rows"] != 384:
        raise RuntimeError("insertion analysis has not passed all assertions")
    OUTPUT.mkdir(exist_ok=True)

    primary = next(item for item in data["arm_layer_means"]
                   if item["cap"] == 5 and item["answer_window"] == 45.0)
    arms = ["D0-E", "D1-E", "D2-E"]
    labels = ["D0", "D1", "D2-MP"]
    components = [
        ("depot_group_acceptances", "Depot-grouped", COLORS["depot"], "///"),
        ("active_trip_insertions", "Frozen-operation insertion",
         COLORS["active"], "xxx"),
        ("dynamic_rejected", "Rejected", COLORS["rejected"], "..."),
    ]
    composition_rows = []
    for arm, label in zip(arms, labels):
        for metric, category, _, _ in components:
            composition_rows.append({
                "arm": label,
                "category": category,
                "mean_requests_per_instance":
                    primary["arms"][arm][metric]["mean"],
                "instances": 32,
            })
    write_csv(OUTPUT / f"{STEM}_composition_source.csv", composition_rows)

    row_lookup = {
        (item["arm"], item["cap"], item["answer_window"], item["instance"]): item
        for item in data["row_metrics"]
    }
    contrast_lookup = {
        (item["cap"], item["answer_window"]):
        item["outcomes"]["active_trip_insertions"]
        for item in data["paired_comparisons"]
        if item["comparison"] == "D2-E_minus_D1-E"
    }
    strata = [(5, 15.0), (5, 45.0), (6, 15.0), (6, 45.0)]
    effect_rows = []
    for cap, window in strata:
        outcome = contrast_lookup[(cap, window)]
        for instance in range(32):
            d2 = row_lookup[("D2-E", cap, window, instance)]["metrics"][
                "active_trip_insertions"]
            d1 = row_lookup[("D1-E", cap, window, instance)]["metrics"][
                "active_trip_insertions"]
            effect_rows.append({
                "vehicles": cap,
                "answer_window_minutes": int(window),
                "instance": instance,
                "paired_difference": d2 - d1,
                "mean_difference": outcome["mean_difference"],
                "bootstrap_95_lower": outcome["pointwise_95_percent_interval"][0],
                "bootstrap_95_upper": outcome["pointwise_95_percent_interval"][1],
            })
    write_csv(OUTPUT / f"{STEM}_effects_source.csv", effect_rows)

    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "dynamic-insertion-v1",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })
    fig, (ax0, ax1) = plt.subplots(
        1, 2, figsize=(178 / 25.4, 78 / 25.4),
        gridspec_kw={"width_ratios": [1.05, 1.25]}, layout="constrained")

    x = np.arange(len(arms))
    bottom = np.zeros(len(arms))
    for metric, category, color, hatch in components:
        values = np.asarray([primary["arms"][arm][metric]["mean"]
                             for arm in arms])
        bars = ax0.bar(x, values, bottom=bottom, width=0.66, label=category,
                       color=color, edgecolor="white", linewidth=0.8,
                       hatch=hatch)
        for bar, value, base in zip(bars, values, bottom):
            if value >= 1.0:
                ax0.text(bar.get_x() + bar.get_width() / 2, base + value / 2,
                         f"{value:.1f}", ha="center", va="center",
                         color="white", fontsize=8, fontweight="bold")
        bottom += values
    ax0.set_xticks(x, labels)
    ax0.set_ylim(0, 26.5)
    ax0.set_ylabel("Mean dynamic requests per instance")
    ax0.set_title("(a) Dynamic-request outcome\n5 vehicles, 45-min response window",
                  loc="left")
    ax0.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    ax0.set_axisbelow(True)
    ax0.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.34),
               ncol=1)

    rng = np.random.default_rng(20261110)
    for index, (cap, window) in enumerate(strata):
        rows = [row for row in effect_rows
                if row["vehicles"] == cap
                and row["answer_window_minutes"] == int(window)]
        values = np.asarray([row["paired_difference"] for row in rows], dtype=float)
        jitter = rng.uniform(-0.12, 0.12, size=len(values))
        ax1.scatter(np.full(len(values), index) + jitter, values,
                    facecolors="none", edgecolors=COLORS["raw"],
                    linewidths=0.7, s=18, alpha=0.75, zorder=2)
        outcome = contrast_lookup[(cap, window)]
        mean = outcome["mean_difference"]
        lower, upper = outcome["pointwise_95_percent_interval"]
        ax1.errorbar(index, mean, yerr=[[mean - lower], [upper - mean]],
                     fmt="D", color=COLORS["mean"], markerfacecolor="white",
                     markeredgewidth=1.5, markersize=6, capsize=4,
                     linewidth=1.6, zorder=3)
    ax1.axhline(0, color="#333333", linewidth=0.8, linestyle="--")
    ax1.set_xticks(range(4), ["5 veh\n15 min", "5 veh\n45 min",
                              "6 veh\n15 min", "6 veh\n45 min"])
    ax1.set_ylabel("D2-MP − D1 active-trip insertions")
    ax1.set_title("(b) Paired insertion gain across strata", loc="left")
    ax1.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    ax1.set_axisbelow(True)
    ax1.text(0.02, 0.98,
             "Open circles: 32 instances\nDiamond: mean; bars: 95% bootstrap interval",
             transform=ax1.transAxes, ha="left", va="top", fontsize=7.5,
             color="#333333")

    pdf_path = OUTPUT / f"{STEM}.pdf"
    svg_path = OUTPUT / f"{STEM}.svg"
    png_path = OUTPUT / f"{STEM}.png"
    fig.savefig(pdf_path, facecolor="white", metadata={
        "Title": "Real-time insertion evidence",
        "Creator": "plot_dynamic_insertion_figure.py",
        "CreationDate": None,
        "ModDate": None,
    })
    fig.savefig(svg_path, facecolor="white", metadata={
        "Title": "Real-time insertion evidence",
        "Creator": "plot_dynamic_insertion_figure.py",
        "Date": None,
    })
    fig.savefig(png_path, dpi=600, facecolor="white", pil_kwargs={
        "compress_level": 6,
    })
    plt.close(fig)
    # Matplotlib writes an alpha channel even with a white facecolor.  The
    # thesis archive requires an opaque RGB raster, so normalize it explicitly.
    with Image.open(png_path) as image:
        image.convert("RGB").save(png_path, compress_level=6, dpi=(600, 600))

    manifest = {
        "source": {SOURCE.name: sha256(SOURCE)},
        "script": {Path(__file__).name: sha256(Path(__file__))},
        "outputs": {
            path.name: sha256(path)
            for path in (pdf_path, svg_path, png_path,
                         OUTPUT / f"{STEM}_composition_source.csv",
                         OUTPUT / f"{STEM}_effects_source.csv")
        },
        "figure_size_mm": [178, 78],
        "png_dpi": 600,
        "uncertainty": "95% instance-level percentile bootstrap; n=32; seed 20261110",
        "transformations": [
            "panel a: instance means from verified primary-layer row metrics",
            "panel b: D2-MP minus D1 per-instance active-trip insertion count",
        ],
        "missing_data": "none in displayed count outcomes",
        "scope": "general thesis figure; no target-journal compliance claim",
    }
    manifest_path = OUTPUT / f"{STEM}_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "passed": True,
        "output": str(OUTPUT),
        "manifest_sha256": sha256(manifest_path),
    }, indent=2))


if __name__ == "__main__":
    main()
