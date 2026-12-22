"""Analyze fixed-deadline deployment without removing missed deadlines."""
import argparse
import json
from pathlib import Path

import numpy as np


def main(run):
    plan = json.loads((run/"protocol.json").read_text())
    assert json.loads((run/"status.json").read_text())["status"] == "completed"
    rows = [json.loads((run/f"instance_{i:03d}.json").read_text()) for i in plan["indices"]]
    n = len(rows)
    methods = ["insertion", *plan["model_sha256"]]
    measures = {}
    for label in methods:
        records = [row["methods"][label] for row in rows]
        for record in records:
            if record["timely"]:
                assert record["chosen_seconds"] <= plan["deadline_seconds"]
                assert not record["audit"]["violations"] and not record["audit"]["unfulfilled"]
        # Failed deadlines provide zero available service and no objective.
        measures[label] = dict(
            ready=np.array([r["timely"] for r in records], dtype=bool),
            coverage=np.array([r["audit"]["completed"] / plan["size"] if r["timely"] else 0 for r in records]),
            objective=np.array([r["cost"]["objective"] if r["timely"] else np.nan for r in records]),
            raw_seconds=np.array([r["raw_seconds"] for r in records]),
            search_timely=np.array([r["search_timely"] for r in records], dtype=bool))
    rng = np.random.default_rng(20261126)
    indices = rng.integers(0, n, size=(20000,n))
    neural = np.array([measures[seed]["coverage"] for seed in methods[1:]]).mean(axis=0)
    insertion = measures["insertion"]["coverage"]
    delta=(neural-insertion)*100
    result = dict(status="passed", size=plan["size"], deadline=plan["deadline_seconds"],
                  n=n, neural_coverage_pct=float(neural.mean()*100),
                  insertion_coverage_pct=float(insertion.mean()*100),
                  paired_difference_pp=float(delta.mean()),
                  ci95=np.quantile(delta[indices].mean(axis=1), [.025,.975]).tolist(),
                  methods={})
    for label, m in measures.items():
        objective = m["objective"][m["ready"]]
        result["methods"][label] = dict(
            available=int(m["ready"].sum()), service_pct_including_misses=float(m["coverage"].mean()*100),
            conditional_mean_objective=float(objective.mean()) if len(objective) else None,
            raw_seconds_mean=float(m["raw_seconds"].mean()), raw_seconds_p95=float(np.quantile(m["raw_seconds"], .95)),
            timely_search_outputs=int(m["search_timely"].sum()))
    output=run/"analysis.json"
    with output.open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    main(parser.parse_args().run)
