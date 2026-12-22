"""Recalculate fifth chapter dynamic freight performance on the archived request streams."""

from pathlib import Path
import numpy as np
import json
import torch

base = Path("thesis_research_20261107/dynamic_equal_epoch_budget_20261127")
S = torch.load(base / "cases.pt", weights_only=True, map_location="cpu")["data"]
arms = ["D1-SP", "D2-SP", "D1-SP-5", "D2-SP-5"]
values = np.zeros((32, 5, 4, 3), int)
for i, s in enumerate(S):
    upper = (s["time_windows"][:, 1].numpy().astype(float) - 10) * 60 + 0.006
    inp = json.load(open(base / f"synthetic_{i:03}.json"))
    for j in range(5):
        d = json.load(
            open(f"experiments/ch5_stability_20261211/synthetic_{i}_{j}.json")
        )
        assert (
            d["types"] == s["node_type"][:50].tolist()
            and d["rel"] == inp["releases"]
            and d["deadlines"] == inp["deadlines"]
        )
        for k, a in enumerate(arms):
            log = d["results"][a]["log"]
            events = {e["node"]: e for e in log if e["event"] == "service"}
            accepted = {e["order"] for e in log if e["event"] == "accept"}
            assert set(events) == accepted | {n + 50 for n in accepted}
            dyn = [
                n
                for n in accepted
                if d["rel"][str(n)] > 0
                and d["types"][n - 1] == 0
                and events[n + 50]["finish"] <= 360 + 1e-8
            ]
            ok = [
                n
                for n in dyn
                if events[n]["start"] <= upper[n - 1]
                and events[n + 50]["arrival"] <= upper[n + 49]
            ]
            values[i, j, k] = [len(dyn), len(dyn) - len(ok), len(ok)]
print(
    "Rows D1 / D2 / D1-5 / D2-5, columns dynamic cargo completed / violation / on time"
)
print(values.sum((0, 1)))
ix = np.random.default_rng(261211).integers(0, 32, (10000, 32))
for b in (0, 2):
    for col in (0, 2):
        delta = (values[:, :, b + 1, col] - values[:, :, b, col]).mean(1)
        print(
            arms[b + 1],
            "-",
            arms[b],
            ["completed", "violation", "on time"][col],
            delta.mean(),
            np.percentile(delta[ix].mean(1), [2.5, 97.5]),
            "positive/tied/negative",
            sum(delta > 0),
            sum(delta == 0),
            sum(delta < 0),
        )
