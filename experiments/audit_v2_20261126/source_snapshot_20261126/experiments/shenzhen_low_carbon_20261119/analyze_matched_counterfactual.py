"""Paired instance-level analysis of the frozen matched counterfactual."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def analyze(run):
    protocol = json.loads((run/"protocol.json").read_text())
    status = json.loads((run/"status.json").read_text())
    assert status["status"] == "completed" and protocol["cases"] == status["cases"] == 128
    rows = [json.loads((run/f"instance_{i:03d}.json").read_text()) for i in range(128)]
    records = []
    for i, row in enumerate(rows):
        assert row["instance"] == i and row["cap"] == 9
        assert row["matched"]["shared"]["accepted"] == row["matched"]["separated"]["accepted"] == list(range(len(row["matched_orders"])))
        assert row["matched"]["shared"]["initial_cost"] == row["matched"]["separated"]["initial_cost"]
        for phase in ("all_requests", "matched"):
            record = dict(instance=i, phase=phase, matched_orders=len(row["matched_orders"]))
            for arm in ("shared", "separated"):
                result = row[phase][arm]
                assert result["audit"]["valid"] and result["audit"]["vehicles"] <= 9
                for key in ("distance", "energy", "completed", "vehicles", "objective", "passenger_delay_cost", "cargo_delay_cost"):
                    record[f"{arm}_{key}"] = result["cost"][key]
            for key in ("distance", "energy", "completed", "vehicles", "objective", "passenger_delay_cost", "cargo_delay_cost"):
                record[f"delta_{key}"] = record[f"shared_{key}"]-record[f"separated_{key}"]
            records.append(record)
    output = run/"analysis"
    output.mkdir(exist_ok=False)
    with (output/"paired.csv").open("x") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    rng = np.random.default_rng(20261126)
    indices = rng.integers(0, 128, size=(20000, 128))
    summary = {}
    for phase in ("all_requests", "matched"):
        selected = [r for r in records if r["phase"] == phase]
        stats = {}
        for key in ("distance", "energy", "completed", "vehicles", "objective", "passenger_delay_cost", "cargo_delay_cost"):
            a = np.array([r[f"shared_{key}"] for r in selected])
            b = np.array([r[f"separated_{key}"] for r in selected])
            delta = a-b
            interval = np.quantile(delta[indices].mean(axis=1), [.025,.975]).tolist()
            stats[key] = dict(shared_mean=float(a.mean()), separated_mean=float(b.mean()),
                              delta=float(delta.mean()), ci95=interval,
                              lower_equal_higher=[int((delta<-1e-8).sum()), int((abs(delta)<=1e-8).sum()),
                                                  int((delta>1e-8).sum())])
        # Electricity price = 1 in the frozen config, so energy-cost numbers
        # correspond numerically to traction kWh. Carbon factor is the old
        # Guangdong position-based scenario, not observed emissions.
        factor = .4419
        stats["co2_kg_scenario"] = {k: (v*factor if isinstance(v, float) else [t*factor for t in v]
                                     if k=="ci95" else v) for k,v in stats["energy"].items()}
        summary[phase] = stats
    result = dict(status="passed", independent_unit="128 paired road scenarios",
                  intervals="20,000 fixed-seed instance bootstrap, pointwise",
                  primary=summary["matched"], secondary=summary["all_requests"],
                  input_sha256={f"instance_{i:03d}.json": sha(run/f"instance_{i:03d}.json") for i in range(128)},
                  protocol_sha256=sha(run/"protocol.json"))
    (output/"summary.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print(json.dumps({k: v for k,v in result.items() if k not in ("input_sha256",)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    analyze(parser.parse_args().run)
