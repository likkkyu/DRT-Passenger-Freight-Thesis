"""Read Table 5-11 candidate limits and order logs, from project root."""
from pathlib import Path
import csv
import gzip
import json
import numpy as np
import torch

source = Path("experiments/model_audit_20261212")
base = Path("thesis_research_20261107/dynamic_equal_epoch_budget_20261127")
sample = torch.load(base/"cases.pt", weights_only=True, map_location="cpu")["data"]

def scan(record, strategy):
    i = int(record["scene"])
    p = source/"extra_events"/("{0}-{arm}-{guard}-{limit}-{scene}.json.gz".format(strategy, **record))
    with gzip.open(p, "rt") as f:
        raw = json.load(f)
    trials = raw["trials"]
    limit = int(record["limit"])
    assert min(trials) >= 0 and max(trials) <= limit
    assert trials.count(limit) == int(record["capped"])
    assert len(trials) == int(record["rounds"]) and sum(trials) == int(record["trials"])
    rel = json.loads((base/f"synthetic_{i:03}.json").read_text())["releases"]
    upper = (sample[i]["time_windows"][:,1].numpy().astype(float) - 10)*60 + .006
    cargo = sample[i]["node_type"][:50].numpy() == 0
    s = {e["node"]: e for e in raw["events"] if e["event"] == "service"}
    dyn = [n for n in range(1,51) if rel[str(n)] > 0 and n+50 in s and s[n+50]["finish"] <= 360+1e-7]
    freight = [n for n in dyn if cargo[n-1]]
    on_time = [n for n in freight if s[n]["start"] <= upper[n-1] and s[n+50]["arrival"] <= upper[n+49]]
    assert len(dyn) == int(record["dyn"]) and len(freight) == int(record["dynF"])
    return [len(trials),trials.count(limit),len(dyn),len(freight),len(on_time)]

print("limit, guard, arm, [rounds, capped, dynamic, dynamic freight, on-time dynamic freight]")
draw = np.random.default_rng(261212).integers(0,32,(10000,32))
for limit in [500,1500]:
    for guard in [0,1]:
        for file, strategy, arm in [("control","Trial","insertion"), ("control","Trial","resequence"), ("wide","Wide","resequence")]:
            with (source/f"{file}{limit}.csv").open() as f:
                rows = [r for r in csv.DictReader(f) if r["arm"] == arm and int(r["guard"]) == guard]
            assert sorted(int(r["scene"]) for r in rows) == list(range(32))
            y = np.array([scan(r,strategy) for r in sorted(rows,key=lambda r:int(r["scene"]))])
            print(limit, guard, arm if file=="control" else "wide", y.sum(axis=0))
            if arm == "insertion":
                baseline = y
            else:
                d = y[:,4] - baseline[:,4]
                print("on-time dynamic freight vs insertion: mean, CI",d.mean(), np.percentile(d[draw].mean(axis=1),[2.5,97.5]))
