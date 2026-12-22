"""Plot post hoc scenario-level heterogeneity from the archived paired runs."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from analyze_dynamic_stochastic_epoch import ARMS, EPS, load, summarize
from analyze_dynamic_service_recheck import delivered

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "dynamic_stochastic_epoch_formal_20261128"


def main():
    primary = summarize(ARCHIVE)
    protocol = load(ARCHIVE / "protocol.json")
    cases = torch.load(ARCHIVE / "cases.pt", weights_only=True, map_location="cpu")["data"]
    leads, effects = [], []
    for index, case in enumerate(cases):
        scene = load(ARCHIVE / f"scenario_{index:03d}.json")
        dynamic = {int(i): t for i, t in scene["releases"].items() if t > EPS}
        leads.append(np.mean([(float(case["time_windows"][i-1, 1]) -
                               protocol["config"]["OPERATION_START"]) * 60 - t
                              for i, t in dynamic.items()]))
        totals = {}
        for row in scene["rows"]:
            orders = delivered(dict(row, releases=scene["releases"]))
            totals[row["label"], row["replication"]] = sum(
                i in dynamic and times[2] <= protocol["closing_minutes"] + EPS
                for i, times in orders.items())
        effects.append(np.mean([totals[ARMS[1], r] - totals[ARMS[0], r]
                                for r in range(protocol["replications"])]))
    effects = np.asarray(effects)
    assert np.isclose(effects.mean(), primary["dynamic_completed_by_closing_difference"])
    loo = (effects.sum() - effects) / (len(effects) - 1)
    fig, ax = plt.subplots(figsize=(6.5, 3.1), layout="constrained")
    ax.scatter(leads, effects, facecolors="white", edgecolors="black", zorder=3)
    ax.axhline(0, color=".55", linewidth=.8)
    ax.axhline(effects.mean(), color=".25", linestyle="--", label="Mean across scenarios")
    ax.set(xlabel="Mean release-to-latest-pickup interval (min)",
           ylabel="Additional completions per run\n(D2-SP minus D1-SP)")
    ax.legend(frameon=False)
    fig.savefig(ROOT / "figures_dynamic_insertion_v1/stochastic_epoch_scenes.png", dpi=300)
    print(f"median={np.median(effects):.3f}, range={effects.min():.3f},{effects.max():.3f}, "
          f"leave-one-out={loo.min():.3f},{loo.max():.3f}")


if __name__ == "__main__":
    main()
