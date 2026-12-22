"""Reconstruct independent dynamic event metrics and paired effects."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from analyze_dynamic_insertion_metrics import reconstruct


def read(path):
    return json.loads(path.read_text())


def main(run):
    plan = read(run/"protocol.json")
    assert not plan["pilot"] and read(run/"status.json") == {"status":"completed","cases":32}
    assert len(set(plan["indices"])) == 32 and not set(plan["indices"]) & set(plan["excluded_development"])
    rows = [read(run/f"instance_{i:03d}.json") for i in plan["indices"]]
    data = {name: [] for name in ("D0", "D1-SP", "D2-MP")}
    for row in rows:
        methods = row["methods"]
        assert set(methods) == set(data)
        reference = methods["D0"]
        for label, record in methods.items():
            assert record["releases"] == reference["releases"] and record["answer_deadlines"] == reference["answer_deadlines"]
            metrics, _ = reconstruct(record)
            assert metrics["dynamic_completed"] == record["dynamic_completed"]
            data[label].append(dict(completed=record["completed"], trips=record["trips"],
                                    **{k: metrics[k] for k in ("dynamic_completed", "active_trip_insertions",
                                                              "depot_group_acceptances", "max_decision_seconds")}))
    rng = np.random.default_rng(20261126)
    indices = rng.integers(0, 32, size=(20000,32))
    summary = {}
    for left,right in (("D1-SP","D0"),("D2-MP","D1-SP")):
        name = f"{left} minus {right}"
        summary[name] = {}
        for metric in data[left][0]:
            a = np.array([r[metric] for r in data[left]])
            b = np.array([r[metric] for r in data[right]])
            diff = a-b
            summary[name][metric] = dict(left=float(a.mean()),right=float(b.mean()),delta=float(diff.mean()),
                                         ci95=np.quantile(diff[indices].mean(axis=1), [.025,.975]).tolist(),
                                         win_tie_loss=[int((diff>1e-8).sum()),int((abs(diff)<=1e-8).sum()),int((diff<-1e-8).sum())])
    out = dict(status="passed", cases=32, methods=summary, max_decision_seconds={
        k: max(row["max_decision_seconds"] for row in v) for k,v in data.items()},
        method="32 paired semi-synthetic road scenarios, pointwise bootstrap intervals, fixed nominal speed",
        hashes={f"instance_{i:03d}.json":hashlib.sha256((run/f"instance_{i:03d}.json").read_bytes()).hexdigest()
                for i in plan["indices"]})
    with (run/"analysis.json").open("x") as f:
        json.dump(out,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in out.items() if k!="hashes"},indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run",type=Path)
    main(p.parse_args().run)
