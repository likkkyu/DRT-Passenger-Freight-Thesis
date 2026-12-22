"""Scene-paired evaluation of initialization and single-plan online insertion."""
import json
from pathlib import Path

import numpy as np
import torch

from audit_dynamic_events import audit_dynamic_log
from threshold_model import ThresholdEngine
from verify_dynamic_trip_ledger import verify_trip_ledger
from run_dynamic_budget_threshold import sha

HERE = Path(__file__).resolve().parent
OUT = HERE / "dynamic_reserved_start_factorial_20261204"
ARCHIVE = HERE / "dynamic_trip_threshold_factorial_20261127"


def estimate(values, draws):
    arr = np.array(values)
    low, high = np.quantile(arr[draws].mean(axis=1), [.025, .975])
    return dict(mean=float(arr.mean()), interval=[float(low), float(high)],
                wins=int(sum(arr > 0)), ties=int(sum(arr == 0)), losses=int(sum(arr < 0)))


def operating_totals(engine, log):
    c = engine.c
    onboard_mass = [0.] * 5
    distance = electricity = 0.
    for event in log:
        kind = event["event"]
        if kind == "service":
            idx = event["node"] - 1
            onboard_mass[event["vehicle"]] += (
                engine.s["demand_passenger"][idx] * c["PASSENGER_CAPACITY"] * c["PASSENGER_WEIGHT_KG"]
                + engine.s["demand_cargo"][idx] * c["CARGO_CAPACITY"] * c["CARGO_UNIT_WEIGHT_KG"])
        elif kind in ("leg_start", "return_leg_start"):
            km = engine.distance[event["source"]][event.get("target", 0)]
            distance += km
            electricity += km * c["ENERGY_BASE"] * (1 + onboard_mass[event["vehicle"]] / c["ENERGY_WEIGHT_REF"])
    assert max(abs(m) for m in onboard_mass) < 1e-5
    return dict(km=distance, kWh=electricity)


def main():
    protocol = json.loads((OUT / "protocol.json").read_text())
    assert sha(ARCHIVE / "cases.pt") == protocol["cases_sha256"]
    cases = torch.load(ARCHIVE / "cases.pt", weights_only=True)["data"]
    by_scene = []
    operations = []
    operating = []
    for i, sample in enumerate(cases):
        archive = json.loads((ARCHIVE / f"synthetic_{i:03}.json").read_text())
        releases = {int(k): v for k, v in archive["releases"].items()}
        deadlines = {int(k): v for k, v in archive["deadlines"].items()}
        rows = json.loads((OUT / f"scene_{i:03}.json").read_text())
        lookup = {(row["constructor"], row["policy"]): row for row in rows}
        assert len(rows) == len(lookup) == 4
        results, commitments = {}, {}
        for ctor in ("trained", "insertion"):
            pair = [lookup[ctor, policy] for policy in ("insertion", "resequence")]
            assert pair[0]["routes"] == pair[1]["routes"]
            commitments[ctor] = {j for route in pair[0]["routes"] for j in route if j <= 50}
            assert all(releases[j] == 0 for j in commitments[ctor])
            base = ThresholdEngine(sample,protocol["physical_config"],protocol["profile"],4,vehicles=5)
            peak_pax, peak_cargo, slack = [], [], []
            for vehicle, route in enumerate(pair[0]["routes"]):
                lp = lc = peak_p = peak_c = 0.
                for node in route:
                    lp += base.s["demand_passenger"][node-1]
                    lc += base.s["demand_cargo"][node-1]
                    peak_p, peak_c = max(peak_p,lp), max(peak_c,lc)
                peak_pax.append(1-peak_p)
                peak_cargo.append(1-peak_c)
                start = max(0.,60*(base.s["time_windows"][route[0]-1][0]-base.c["OPERATION_START"]
                                -base.distance[0][route[0]]/base.c["VEHICLE_SPEED"]))
                t = start
                prev = 0
                for node in route:
                    t = max(t+60*base.distance[prev][node]/base.c["VEHICLE_SPEED"],
                            60*(base.s["time_windows"][node-1][0]-base.c["OPERATION_START"])) + 60*base.c["SERVICE_TIME"]
                    prev = node
                t += 60*base.distance[prev][0]/base.c["VEHICLE_SPEED"]
                slack.append(min(60*(base.c["OPERATION_END"]-base.c["OPERATION_START"])-t,
                                 60*base.c["MAX_TRIP_TIME"]-(t-start)))
            operations.append(dict(scene=i,constructor=ctor,first_trips=len(peak_pax),
                booked=len(commitments[ctor]),mean_return_slack=float(np.mean(slack)),
                passenger_headroom=float(np.mean(peak_pax)),cargo_headroom=float(np.mean(peak_cargo))))
            for row in pair:
                engine = ThresholdEngine(sample, protocol["physical_config"], protocol["profile"], 4, vehicles=5)
                audit = audit_dynamic_log(engine, releases, row["log"], 5, minimum_orders=4,
                                          turnaround=5, answer_deadlines=deadlines)
                operating.append(dict(scene=i, constructor=ctor, policy=row["policy"],
                    passengers=sum(int(engine.s["node_type"][o-1]) == 1 for o in audit["delivered"]),
                    freight=sum(int(engine.s["node_type"][o-1]) == 0 for o in audit["delivered"]),
                    **operating_totals(engine,row["log"])))
                trips, completed = verify_trip_ledger(row["log"], 50)
                assert trips == row["trips"] and completed == row["completed"]
                assert sum(releases[o] > 0 for o in audit["delivered"]) == row["dynamic"]
            results[ctor] = [row["dynamic"] for row in pair]
        results["same_commitments"] = commitments["trained"] == commitments["insertion"]
        by_scene.append(results)
    n = len(cases)
    assert n == protocol["scenario_count"] == 32
    draws = np.random.default_rng(261204).integers(0, n, (20000, n))
    means, effects = {}, {}
    for ctor in ("trained", "insertion"):
        data = np.array([row[ctor] for row in by_scene])
        means[ctor] = data.mean(axis=0).tolist()
        effects[ctor] = data[:, 1] - data[:, 0]
    interaction = effects["trained"] - effects["insertion"]
    summary = dict(arm_means=means, contrasts={k:estimate(v, draws) for k,v in effects.items()},
                   interaction=estimate(interaction, draws), n=n,
                   identical_initial_order_sets=sum(row["same_commitments"] for row in by_scene),
                   scenes=by_scene, first_trip_diagnostics=operations, operating_totals=operating)
    (OUT / "analysis.json").write_text(json.dumps(summary, indent=2))
    print({k:v for k,v in summary.items() if k != "scenes"})


if __name__ == "__main__":
    main()
