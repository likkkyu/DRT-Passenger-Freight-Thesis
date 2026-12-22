"""Validate and plot the complete preregistered static sensitivity grid."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def read(path):
    return json.loads(path.read_text())


def write_table(path, rows):
    with path.open("x") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load(run, protocol):
    data = {}
    baseline_signatures = read(run / "p60_k9/input_signatures.json")
    expected = set(protocol["instance_seeds"])
    training_seeds = {str(model["seed"]) for model in protocol["models"]}
    for ratio, cap in protocol["cells"]:
        directory = run / f"p{ratio}_k{cap}"
        records = read(directory / "results.json")
        assert len(records) == len(expected) and {row["seed"] for row in records} == expected
        assert [row["seed"] for row in records] == protocol["instance_seeds"]
        if ratio == 60:
            assert read(directory / "input_signatures.json") == baseline_signatures
            assert (directory / "scenarios.pt").read_bytes() == (run / "p60_k9/scenarios.pt").read_bytes()
        raw_rows = []
        for row in records:
            assert set(row["neural"]) == training_seeds
            groups = [("neural", seed, result) for seed, result in row["neural"].items()]
            groups.append(("insertion", "", row["insertion"]))
            for method, seed, result in groups:
                for phase in ("raw", "hybrid"):
                    route = result[phase]
                    audit, cost = route["audit"], route["cost"]
                    assert 0 <= audit["vehicles"] <= cap and not audit["violations"] and not audit["unfulfilled"]
                    assert sum(route["trip_completed"]) == audit["completed"] and all(x >= 4 for x in route["trip_completed"])
                    raw_rows.append(dict(
                        ratio=ratio, cap=cap, instance_seed=row["seed"], method=method, phase=phase,
                        training_seed=seed, served=audit["completed"], passenger_served=route["passenger_completed"],
                        cargo_served=route["cargo_completed"], passenger_total=row["passenger_total"],
                        cargo_total=row["cargo_total"], dispatches=audit["vehicles"],
                        cap_hit=int(audit["vehicles"] == cap), objective=cost["objective"],
                        seconds=result["seconds"] if phase == "hybrid" else ""))
        data[ratio, cap] = raw_rows
    for seed in expected:
        counts = [
            next(row["passenger_total"] for row in data[ratio, 9] if row["instance_seed"] == seed)
            for ratio, cap in sorted(data) if cap == 9
        ]
        assert counts == sorted(counts)
    return data


def summarize(data, protocol):
    n = len(protocol["instance_seeds"])
    indices = np.random.default_rng(20261123).integers(0, n, size=(20000, n))
    fields = ("served", "dispatches", "cap_hit", "objective", "passenger_served", "cargo_served")
    summary = []
    for (ratio, cap), rows in data.items():
        realized = 2*np.array([r["passenger_total"] for r in rows if r["method"] == "insertion" and r["phase"] == "raw"])
        lo, hi = np.quantile(realized[indices].mean(axis=1), [.025, .975])
        summary.append(dict(ratio=ratio, cap=cap, method="input", phase="", metric="passenger_share",
                            mean=realized.mean(), lo=lo, hi=hi, delta="", delta_lo="", delta_hi="",
                            instances=n, seed=""))
        for method in ("neural", "insertion"):
            for phase in ("raw", "hybrid"):
                group = [r for r in rows if r["method"] == method and r["phase"] == phase]
                baseline = [r for r in data[60, 9] if r["method"] == method and r["phase"] == phase]
                seeds = sorted({r["training_seed"] for r in group})
                per_seed = np.array([[[r[f] for f in fields] for r in group if r["training_seed"] == seed] for seed in seeds])
                values = per_seed.mean(axis=0)
                ref = np.array([[[r[f] for f in fields] for r in baseline if r["training_seed"] == seed] for seed in seeds]).mean(axis=0)
                for i, metric in enumerate(fields[:4]):
                    scale = {"served": 2, "cap_hit": 100}.get(metric, 1)
                    observed = values[:, i] * scale
                    delta = observed - ref[:, i] * scale
                    lo, hi = np.quantile(observed[indices].mean(axis=1), [.025, .975])
                    dlo, dhi = np.quantile(delta[indices].mean(axis=1), [.025, .975])
                    summary.append(dict(ratio=ratio, cap=cap, method=method, phase=phase, metric=metric,
                                        mean=observed.mean(), lo=lo, hi=hi, delta=delta.mean(), delta_lo=dlo,
                                        delta_hi=dhi, instances=n, seed="pooled_checkpoints"))
                for j, seed in enumerate(["pooled_checkpoints", *seeds] if method == "neural" else ["pooled_checkpoints"]):
                    points = values if j == 0 else per_seed[j-1]
                    for index, kind in [(4, "passenger"), (5, "cargo")]:
                        denominator = np.array([r[f"{kind}_total"] for r in group if r["training_seed"] == seeds[0]])
                        num = points[:, index]
                        dist = 100*num[indices].sum(axis=1)/denominator[indices].sum(axis=1)
                        lo, hi = np.quantile(dist, [.025, .975])
                        summary.append(dict(ratio=ratio, cap=cap, method=method, phase=phase, metric=kind,
                                            mean=100*num.sum()/denominator.sum(), lo=lo, hi=hi, delta="",
                                            delta_lo="", delta_hi="", instances=n, seed=seed))
                if method == "neural":
                    for seed, values_for_seed in zip(seeds, per_seed, strict=True):
                        summary.append(dict(ratio=ratio, cap=cap, method=method, phase=phase, metric="served",
                                            mean=2*values_for_seed[:, 0].mean(), lo="", hi="", delta="",
                                            delta_lo="", delta_hi="", instances=n, seed=seed))
    return summary


def plot(out, rows, n):
    matplotlib.rcParams.update({"pdf.fonttype": 42, "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 5.8), layout="constrained")
    styles = {"neural": ("#0072B2", "o", "-"), "insertion": ("#B34F00", "s", "--")}
    for column, factor in enumerate(("ratio", "cap")):
        fixed = "cap" if factor == "ratio" else "ratio"
        for row_index, metric in enumerate(("served", "dispatches")):
            ax = axes[row_index, column]
            for method, (color, marker, ls) in styles.items():
                points = sorted((r for r in rows if r["metric"] == metric and r["method"] == method
                                 and r["phase"] == "hybrid" and r["seed"] == "pooled_checkpoints"
                                 and r[fixed] == (9 if fixed == "cap" else 60)),
                                key=lambda r: r[factor])
                x = [r[factor] for r in points]
                y = np.array([r["mean"] for r in points])
                ax.errorbar(x, y, yerr=[np.maximum(0,y-[r["lo"] for r in points]),
                                       np.maximum(0,[r["hi"] for r in points]-y)],
                            color=color, marker=marker, ls=ls, capsize=2, markersize=4,
                            label="Neural + short LNS" if method == "neural" else "Insertion + short LNS")
            ax.set_xticks(x)
            ax.set_xlabel("Passenger probability (%)" if factor == "ratio" else "Maximum dispatches per instance")
            ax.set_ylabel("Orders served (%)" if metric == "served" else "Dispatches used (mean)")
            ax.grid(axis="y", alpha=.25)
    axes[0, 0].set_title("(a) Request composition")
    axes[0, 1].set_title("(b) Dispatch cap")
    axes[0, 0].legend(frameon=False, fontsize=8)
    for row_index in range(2):
        lower = min(ax.get_ylim()[0] for ax in axes[row_index])
        upper = max(ax.get_ylim()[1] for ax in axes[row_index])
        for ax in axes[row_index]:
            ax.set_ylim(max(0, lower), min(100.7, upper) if row_index == 0 else upper)
    fig.suptitle(f"Static N50 sensitivity · {n} instances per condition\nPointwise 95% instance bootstrap intervals")
    for ext in ("pdf", "png", "svg"):
        fig.savefig(out / f"sensitivity.{ext}", dpi=400, facecolor="white")
    plt.close(fig)


def plot_class_rates(out, rows):
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 5.8), sharey=True, layout="constrained")
    for i, method in enumerate(("neural", "insertion")):
        for j, (variable, fixed, reference) in enumerate((("ratio", "cap", 9), ("cap", "ratio", 60))):
            ax = axes[i, j]
            for metric, color, marker, linestyle in (("passenger", "#0072B2", "o", "-"), ("cargo", "#B34F00", "s", "--")):
                points = sorted((r for r in rows if r["method"] == method and r["phase"] == "hybrid"
                                 and r["seed"] == "pooled_checkpoints" and r["metric"] == metric and r[fixed] == reference),
                                key=lambda r: r[variable])
                x = [r[variable] for r in points]
                ax.plot(x, [r["mean"] for r in points], color=color, marker=marker, ls=linestyle,
                        markersize=4, label=metric.capitalize())
                ax.vlines(x, [r["lo"] for r in points], [r["hi"] for r in points], color=color)
            ax.set_xticks(x)
            ax.set_xlabel("Passenger probability (%)" if j == 0 else "Maximum dispatches per instance")
            ax.set_ylabel("Class service rate (%)")
            ax.set_title(("Neural" if i == 0 else "Insertion") + " + short LNS")
            ax.grid(axis="y", alpha=.25)
    lower, _ = axes[0, 0].get_ylim()
    axes[0, 0].set_ylim(max(0, lower), 100.7)
    axes[0, 0].legend(frameon=False, fontsize=8)
    fig.suptitle("Passenger and cargo service · Pointwise 95% instance bootstrap intervals")
    for ext in ("pdf", "png", "svg"):
        fig.savefig(out / f"sensitivity_by_class.{ext}", dpi=400, facecolor="white")
    plt.close(fig)


def main(run):
    protocol = read(run / "protocol.json")
    status = read(run / "status.json")
    assert not protocol["pilot"] and status == {"status": "completed", "cells": 13}
    data = load(run, protocol)
    out = run / "analysis"
    out.mkdir()
    rows = summarize(data, protocol)
    write_table(out / "instance_results.csv", [row for batch in data.values() for row in batch])
    write_table(out / "summary.csv", rows)
    plot(out, rows, len(protocol["instance_seeds"]))
    plot_class_rates(out, rows)
    provenance = {
        "status": "complete", "matplotlib": matplotlib.__version__, "dpi": 400,
        "uncertainty": "20,000 common-instance bootstrap draws, seed 20261123; 95% pointwise percentile intervals conditional on fixed checkpoints",
        "caption": "N50. The ratio slice fixes the dispatch cap at nine; the cap slice fixes passenger probability at 60%. Lines join observed levels. Class rates use completed class orders divided by all requests of that class.",
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
    }
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    main(parser.parse_args().run)
