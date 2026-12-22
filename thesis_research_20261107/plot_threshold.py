"""Plot dispatch threshold effects from the verified confirmation summary."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    p = args.directory
    results = json.loads((p / "summary.json").read_text())
    verification = json.loads((p / "verification.json").read_text())
    if verification["status"] != "passed" or results["rows_sha256"] != verification["rows_sha256"]:
        raise ValueError("Results and verification disagree")
    fig, (left, right) = plt.subplots(1, 2, figsize=(7.3, 3.1), layout="constrained")
    for cap, color, marker, offset, line in [(5, "#0072B2", "o", -.09, "-"), (6, "#D55E00", "s", .09, "--")]:
        group = sorted((r for r in results["summary"] if r["cap"] == cap), key=lambda r: r["minimum"])
        mins = [r["minimum"] for r in group]
        effects = [r["paired_difference_vs_4"] for r in group]
        low = [v - r["pointwise_interval_vs_4"][0] for r, v in zip(group, effects)]
        high = [r["pointwise_interval_vs_4"][1] - v for r, v in zip(group, effects)]
        left.errorbar([m + offset for m in mins], effects, yerr=[low, high], marker=marker, color=color,
                      linestyle="none", capsize=3, label=f"{cap} vehicles")
        right.plot(mins, [r["trips"] for r in group], marker=marker, color=color, linestyle=line)
    left.axhline(0, color="#666666", linewidth=.8, zorder=0)
    left.set(ylabel="Change in completed orders vs. 4", title="(a) Service coverage")
    right.set(ylabel="Mean dispatched trips per instance", title="(b) Trip count")
    left.legend(loc="lower left", frameon=False)
    for ax in (left, right):
        ax.set(xlabel="Minimum completed orders per trip", xticks=[1, 2, 4, 6], xlim=(.55, 6.45))
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="y", color="#DDDDDD", linewidth=.5)
        ax.set_axisbelow(True)
    fig.suptitle("32 paired N50 instances, 5-minute depot turnaround", fontsize=10)
    with matplotlib.rc_context({"pdf.fonttype": 42}):
        fig.savefig(p / "dispatch_threshold.pdf")
    fig.savefig(p / "dispatch_threshold.png", dpi=180)


if __name__ == "__main__":
    main()
