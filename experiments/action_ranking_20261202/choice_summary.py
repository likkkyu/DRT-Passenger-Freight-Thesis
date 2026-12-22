"""Aggregate frozen policies within scene before paired resampling."""
import json
import argparse
from pathlib import Path
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--conflict", action="store_true")
conflict = parser.parse_args().conflict
folder = Path(__file__).parent / ("conflict" if conflict else "first_choice")
eligible = 0
wins = 0
losses = 0
plan = json.loads((folder/"protocol.json").read_text())
metrics = ["objective", "completed", "distance", "energy"]
effects = []
pivots = []
for index in range(plan["cases"]):
    rows = json.loads((folder/f"scene_{index:03}.json").read_text())
    base = rows["nearest"]
    if conflict and base["opportunities"]:
        eligible += 1
    diffs = []
    for label in plan["models"]:
        row = rows[label]
        pivot = row["pivot"]
        pivots.append(pivot)
        if pivot is None:
            assert row == base
        else:
            assert pivot == next(i for i,(a,b) in enumerate(zip(row["actions"],base["actions"])) if a != b)
        if conflict:
            assert row["opportunities"] == base["opportunities"]
            if pivot is not None:
                step, valid = base["opportunities"][0]
                assert pivot == step and row["actions"][step] in valid and base["actions"][step] in valid
        wins += int(row["objective"] < base["objective"] - 1e-8)
        losses += int(row["objective"] > base["objective"] + 1e-8)
        diffs.append([row[k]-base[k] for k in metrics])
    effects.append(np.mean(diffs, axis=0))
values = np.array(effects)
sample = np.random.default_rng(261207643).choice(values, (100000, len(values))).mean(axis=1)
summary = dict(disagreements=sum(p is not None for p in pivots), first=pivots.count(0),
               lower=int(sum(values[:,0] < -1e-8)), higher=int(sum(values[:,0] > 1e-8)))
for i, key in enumerate(metrics):
    summary[key] = [values[:,i].mean(), *np.quantile(sample[:,i], [.025,.975])]
summary.update(wins=wins, losses=losses, scenes=len(values))
if conflict:
    summary["eligible"] = eligible
print(summary)
(folder/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
