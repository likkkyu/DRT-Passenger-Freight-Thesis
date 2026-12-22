"""Read saved decisions only. Run with the original torch+numpy environment."""
import hashlib
import json
from pathlib import Path
from statistics import mean

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
T = ROOT / "thesis_research_20261107"
E = ROOT / "experiments"
BASE = T / "dynamic_trip_threshold_factorial_20261127"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def static():
    for n in (50, 100):
        folder = E / "audit_v2_20261126" / f"equal_budget_formal_n{n}"
        plan = read(folder / "protocol.json")
        records = {"neural": [], "insertion": []}
        assert len(set(plan["indices"])) == (32 if n == 50 else 30)
        for i in plan["indices"]:
            row = read(folder / f"instance_{i:03}.json")
            assert row["instance"] == i
            assert set(row["methods"]) == {"insertion", *plan["model_sha256"]}
            for label, rec in row["methods"].items():
                assert rec["timely"] and rec["chosen_seconds"] <= plan["deadline_seconds"]
                for field in ("raw_audit", "audit"):
                    assert not rec[field]["violations"] and not rec[field]["unfulfilled"]
                    assert rec[field]["completed"] + rec[field]["rejected"] == n
                records["insertion" if label == "insertion" else "neural"].append(rec)
        for key, items in records.items():
            print(n, key, "initial %, final %, construction s, iterations",
                  *[round(mean(r[x]["completed"] for r in items) * 100 / n, 5)
                    for x in ["raw_audit", "audit"]],
                  round(mean(r["raw_seconds"] for r in items), 4),
                  round(mean(r["iterations"] for r in items), 3))
    folder = E / "action_ranking_20261202" / "formal"
    for arm in ["random", "nearest", "trained"]:
        values = []
        for i in range(32):
            rows = read(folder / f"scene_{i:03}.json")
            group = [r["initial"] for label, r in rows.items() if label.startswith(arm)]
            assert len(group) == (1 if arm == "nearest" else 3)
            values.append([mean(r["completed"] for r in group) * 2,
                           mean(r["objective"] for r in group)])
        print(arm, "initial %, J", np.mean(values, axis=0))


def summarize(rows, key):
    x = np.array(rows)
    n = len(x)
    print(key, "scenes", n, "same first commitments", int(x[:, 0].sum()))
    for label, pos in [("DRL preserve", 1), ("DRL reorder", 4),
                       ("paired preserve", 7), ("paired reorder", 10)]:
        print(label, "released completions / passenger / cargo", x[:, pos:pos+3].mean(0))
    if n < 10:
        return
    indices = np.random.default_rng(261217).integers(0, n, (20000, n))
    for label, delta in [("reorder all DRL - paired", x[:,4] - x[:,10]),
                         ("reorder cargo DRL - paired", x[:,6] - x[:,12]),
                         ("reorder gain DRL - paired", (x[:,4]-x[:,1]) - (x[:,10]-x[:,7]))]:
        print(label, delta.mean(), np.quantile(delta[indices].mean(1), [.025, .975]))


def dynamic():
    samples = torch.load(BASE / "cases.pt", weights_only=True, map_location="cpu")["data"]
    for folder in [T / "raw_start_20261207", T / "dynamic_reserved_start_factorial_20261204"]:
        plan = read(folder / "protocol.json")
        assert sha(BASE / "cases.pt") == plan["cases_sha256"]
        assert plan["network_seed"] == 1234 and plan["scenario_count"] == 32
        rows = []
        for i in range(32):
            meta = read(BASE / f"synthetic_{i:03}.json")
            records = read(folder / f"scene_{i:03}.json")
            assert [(r["constructor"],r["policy"]) for r in records] == [
                (a,b) for a in ("trained","insertion") for b in ("insertion","resequence")]
            starts, counts = [], []
            for rec in records:
                starts.append({j for route in rec["routes"] for j in route if j <= 50})
                assert starts[-1] <= set(meta["reservation"])
                served = [e["node"]-50 for e in rec["log"]
                          if e["event"] == "service" and e["node"] > 50]
                assert len(served) == len(set(served)) == rec["completed"]
                dyn = [j for j in served if meta["releases"][str(j)] > 0]
                assert len(dyn) == rec["dynamic"]
                pax = sum(int(samples[i]["node_type"][j-1]) == 1 for j in dyn)
                counts.extend([len(dyn), pax, len(dyn)-pax])
            assert starts[0] == starts[1] and starts[2] == starts[3]
            rows.append([starts[0] == starts[2], *counts])
        summarize(rows, folder.name)
        if plan["lns_iterations"] == 50:
            summarize([r for r in rows if r[0]], "post hoc common-set subset")


if __name__ == "__main__":
    static()
    dynamic()

