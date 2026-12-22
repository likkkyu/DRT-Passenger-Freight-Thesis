"""Replay every saved threshold result and verify evidence provenance."""

import argparse
import json
import math
from pathlib import Path

from audit_joint import audit
from threshold_study import ROOT, aggregate, sha
from verify_paired_fleet import fingerprints


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    p = args.directory
    plan = json.loads((p / "protocol.json").read_text())
    summary = json.loads((p / "summary.json").read_text())
    if summary["status"] != "completed":
        raise ValueError("Threshold study did not complete")
    for name, field in (("protocol.json", "protocol_sha256"), ("cases.pt", "scenario_sha256"),
                        ("rows.jsonl", "rows_sha256")):
        if sha(p / name) != summary[field]:
            raise ValueError(f"Hash mismatch for {name}")
    for source, expected in plan["source_sha256"].items():
        if sha(ROOT / source) != expected:
            raise ValueError(f"Hash mismatch for {source}")
    data, identities = fingerprints(p / "cases.pt")
    for old in summary["checked_no_overlap_with"]:
        if identities & fingerprints(ROOT / old)[1]:
            raise ValueError(f"Repeated physical instance from {old}")
    rows = [json.loads(line) for line in (p / "rows.jsonl").read_text().splitlines()]
    indexed = {(r["instance"], r["cap"], r["minimum"]): r for r in rows}
    keys = {(i, f, m) for i in range(plan["cases"]) for f in plan["caps"] for m in plan["minima"]}
    if len(data) != plan["cases"] or len(rows) != len(keys) or indexed.keys() != keys:
        raise ValueError("Missing or duplicate arm result")
    c = plan["config"]
    for (i, cap, minimum), row in indexed.items():
        sample = data[i]
        locations = [sample["depot"].tolist(), *sample["loc"].tolist()]
        n = len(sample["loc"]) // 2
        for arm in ("pool_only", "plan"):
            v = row[arm]
            orders, late = audit(sample, c, v["routes"], v["chains"], cap, plan["turnaround_minutes"], minimum)
            pax = sum(int(sample["node_type"][j - 1]) == 1 for j in orders)
            empty = 0.
            for route in v["routes"]:
                aboard = set()
                for a, b in zip([0, *route], [*route, 0]):
                    if not aboard:
                        empty += math.dist(locations[a], locations[b]) * c["AREA_SIZE"]
                    if 0 < b <= n:
                        aboard.add(b)
                    elif b > n:
                        aboard.remove(b - n)
            if (len(orders) != v["completed"] or pax != v["passenger_completed"]
                    or len(orders) - pax != v["cargo_completed"]
                    or sorted(set(range(1, n + 1)) - set(orders)) != v["declined"]
                    or v["orders_per_trip"] != [len(r) // 2 for r in v["routes"]]
                    or len(v["routes"]) != v["trips"] or v["trips"] > plan["max_trips"]
                    or len(v["chains"]) != v["vehicles"]
                    or abs(empty - v["empty_km"]) > 1e-7
                    or abs(late[0] - v["passenger_lateness_minutes"]) > 1e-7
                    or abs(late[1] - v["cargo_lateness_minutes"]) > 1e-7):
                raise ValueError((i, cap, minimum, arm, "Metrics differ from certificate"))
        if row["plan"]["completed"] < row["pool_only"]["completed"]:
            raise ValueError("Plan did not retain exact initial coverage")

    for i in range(len(data)):
        for cap in plan["caps"]:
            values = [indexed[i, cap, m]["pool_only"]["completed"] for m in plan["minima"]]
            if values != sorted(values, reverse=True):
                raise ValueError("Fixed-pool coverage decreased when minimum relaxed")
        for m in plan["minima"]:
            values = [indexed[i, cap, m]["pool_only"]["completed"] for cap in plan["caps"]]
            if values != sorted(values):
                raise ValueError("Fixed-pool coverage decreased when fleet expanded")
    pax = sum(int((s["node_type"][:50] == 1).sum()) for s in data)
    if aggregate(rows, (pax, 50 * len(data) - pax)) != summary["summary"]:
        raise ValueError("Summary cannot be reproduced from row data")
    print(json.dumps(dict(status="passed", independent_instances=len(data), audited_plans=2 * len(rows),
                          nested_fixed_pool=True, summary_recomputed=True,
                          scenario_sha256=summary["scenario_sha256"], rows_sha256=summary["rows_sha256"]), indent=2))


if __name__ == "__main__":
    main()
