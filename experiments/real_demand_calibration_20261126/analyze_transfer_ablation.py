"""Verify replay compatibility and estimate the paired Shenzhen component effects."""

import argparse
import math

import numpy as np
import torch

from analyze_calibrated_validation import HERE, ROOT, read, reconstruct, sha, verify


def main(run):
    n = 32
    plan, rows = verify(run, n)
    cases_file = HERE / "formal_cases/cases.pt"
    old = HERE / "formal_dynamic"
    assert plan["input_sha256"] == sha(cases_file) == read(old / "protocol.json")["input_sha256"]
    samples = torch.load(cases_file, map_location="cpu", weights_only=True)["data"]
    boot = np.random.default_rng(20261126).integers(0, n, size=(20000, n))
    arms = ("D1-SP", "D2-SP", "D2-MP")
    metrics = {arm: [] for arm in arms}
    epochs = {arm: [] for arm in arms}
    arrivals = {arm: [] for arm in arms}
    opening = read(ROOT / "experiments/shenzhen_real_road_20261112/formal_p1_v1/plan.json")[
        "physical_config"]["OPERATION_START"]
    for i, (row, sample) in enumerate(zip(rows, samples, strict=True)):
        before = read(old / f"instance_{i:03d}.json")["methods"]
        assert row["instance"] == i and set(row["methods"]) == set(arms)
        for arm in arms:
            result = row["methods"][arm]
            reference = before["D1-SP"]
            for key in ("releases", "answer_deadlines"):
                assert result[key] == reference[key]
            if arm in before:
                assert result["log"] == before[arm]["log"]
            rebuilt, _ = reconstruct(result)
            assert rebuilt["dynamic_completed"] == result["dynamic_completed"]
            duration = result["decision_epoch_seconds"]
            assert duration and all(math.isfinite(t) and t >= 0 for t in duration)
            assert max(duration) >= result["max_decision_seconds"]
            epochs[arm].extend(duration)
            delivery = {e["node"] - 50: float(e["arrival"]) for e in result["log"]
                        if e["event"] == "service" and e["node"] > 50}
            assert len(delivery) == result["completed"]
            arrivals[arm].append(delivery)
            late = sum(max(0, t - (float(sample["time_windows"][order + 49][1]) - opening) * 60)
                       for order, t in delivery.items())
            metrics[arm].append({**{k: rebuilt[k] for k in
                                  ("dynamic_completed", "active_trip_insertions")},
                                 "delivery_lateness_minutes": late})

    def effect(values):
        d = np.asarray(values)
        return dict(delta=float(d.mean()), ci95=np.quantile(d[boot].mean(1), [.025, .975]).tolist(),
                    positive_tied_negative=[int((d > 1e-8).sum()), int((abs(d) <= 1e-8).sum()),
                                            int((d < -1e-8).sum())])

    effects = {}
    for left, right in (("D2-SP", "D1-SP"), ("D2-MP", "D2-SP")):
        contrasts = {key: effect([a[key] - b[key] for a, b in
                                  zip(metrics[left], metrics[right], strict=True)])
                     for key in metrics[left][0]}
        common = [set(a) & set(b) for a, b in zip(arrivals[left], arrivals[right], strict=True)]
        assert all(common)
        contrasts["common_order_delivery_arrival_minutes"] = effect([
            sum(a[k] - b[k] for k in keys) / len(keys)
            for a, b, keys in zip(arrivals[left], arrivals[right], common, strict=True)])
        effects[f"{left} minus {right}"] = contrasts
    import json
    summary = dict(scenarios=n, archive_log_matches=2*n, audited_trajectories=3*n,
                   scope="post-hoc paired scenario comparison conditional on frozen demand proxies",
                   effects=effects, epoch_seconds={
                       arm: dict(events=len(v), p50=float(np.quantile(v, .5)),
                                 p95=float(np.quantile(v, .95)), p99=float(np.quantile(v, .99)),
                                 maximum=max(v)) for arm, v in epochs.items()})
    with (run / "analysis.json").open("x") as out:
        json.dump(summary, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    main(parser.parse_args().run)
