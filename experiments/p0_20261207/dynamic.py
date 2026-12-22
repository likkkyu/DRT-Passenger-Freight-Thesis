"""Audit saved dispatch histories and compare constructors within online policy."""
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
THESIS = HERE.parents[1]/"thesis_research_20261107"
sys.path.insert(0, str(THESIS))
import analyze_reserved_start_factorial as archive


def read(path):
    return json.loads(path.read_text())


def main():
    folders = [THESIS/"raw_start_20261207", archive.OUT]
    plans = [read(path/"protocol.json") for path in folders]
    for key in ("cases_sha256", "checkpoint_sha256", "physical_config", "profile", "state_kwargs"):
        assert plans[0][key] == plans[1][key]
    assert [p["lns_iterations"] for p in plans] == [0, 50]
    draws = np.random.default_rng(26120789).integers(0, 32, (20000, 32))
    summary = {}
    for folder, plan in zip(folders, plans):
        if folder == folders[0]:
            archive.OUT = folder
            archive.main()
        analysis = read(folder/"analysis.json")
        for policy in ("insertion", "resequence"):
            by_arm = {}
            for ctor in ("trained", "insertion"):
                observations = []
                for i in range(32):
                    rows = read(folder/f"scene_{i:03}.json")
                    row, = [r for r in rows if r["constructor"] == ctor and r["policy"] == policy]
                    op, = [r for r in analysis["operating_totals"] if r["scene"] == i and
                           r["constructor"] == ctor and r["policy"] == policy]
                    assert row["completed"] == op["passengers"]+op["freight"]
                    observations.append(dict(initial=sum(len(r)//2 for r in row["routes"]),
                        reserved=row["completed"]-row["dynamic"], dynamic=row["dynamic"],
                        total=row["completed"], kwh=op["kWh"], km=op["km"]))
                by_arm[ctor] = observations
            result = {}
            for key in observations[0]:
                a,b = [np.array([r[key] for r in group]) for group in by_arm.values()]
                result[key] = dict(neural=float(a.mean()), insertion=float(b.mean()),
                                   difference=archive.estimate(a-b, draws))
            summary[f'{plan["lns_iterations"]}_{policy}'] = result
    (HERE/"dynamic.json").write_text(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
