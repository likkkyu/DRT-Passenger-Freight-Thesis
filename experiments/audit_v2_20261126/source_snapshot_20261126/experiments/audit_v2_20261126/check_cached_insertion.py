"""Compare cached insertion against all preserved strict-insertion test starts."""
import argparse
import json
from pathlib import Path
import sys

from cached_insertion import RouteEngine, make_start
from validated_audit import ROOT, audit

import torch


def read(path):
    return json.loads(path.read_text())


def audit_config(c, n):
    return dict(start=c["OPERATION_START"], end=c["OPERATION_END"], area=c["AREA_SIZE"],
                speed=c["VEHICLE_SPEED"], trip=c["MAX_TRIP_TIME"], service=c["SERVICE_TIME"],
                ride=c["PASSENGER_MAX_RIDE_TIME_MINUTES"]/60,
                excess=c["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"]/60, max_open=6,
                min_dispatch=4, hard_cargo=c["HARD_CARGO_PICKUP_TIMEWINDOW"], vehicles=(n+5)//6)


def compare(data, records, config, profile, n):
    rows = []
    for index, sample in enumerate(data):
        old_actions, old_cost = records[index]
        engine = RouteEngine(sample, config, profile)
        routes = make_start(engine)
        actions = engine.actions(routes)
        cost = engine.cost(routes)
        checked = audit(sample, actions, audit_config(config, n))
        assert not checked["violations"] and not checked["unfulfilled"]
        old_checked = audit(sample, old_actions, audit_config(config, n))
        assert not old_checked["violations"] and not old_checked["unfulfilled"]
        rows.append(dict(instance=index, actions_equal=actions == old_actions,
                         completed_delta=cost["completed"]-old_checked["completed"],
                         objective_delta=cost["objective"]-old_cost["objective"],
                         actions=actions, cost=cost, audit=checked))
    return rows


def main(out):
    torch.set_num_threads(1)
    base = ROOT / "experiments/neural_confirmation_20261107/confirmation_v1"
    plan = read(base/"plan.json")
    data = torch.load(base/"common_n50_seed20711369.pt", map_location="cpu", weights_only=False)["data"]
    n50_reports = [read(base/"controls"/f"instance_{i}.json")["initial"] for i in range(32)]
    rows50 = compare(data, [(r["actions"],r["cost"]) for r in n50_reports],
                     plan["physical_config"], plan["normalization_profile"], 50)
    # Match the canonical N100 runner's data generation and config imports.
    sys.path.insert(0, str(ROOT/"experiments/drl_canonical_audit_20261115"))
    import audit_common as common
    from evaluate_lazy_v4_canonical import install_lazy_patches
    from problem_mcvrptw_v2 import MCVRPPDTWDataset
    install_lazy_patches()
    profile = common.profile(100)
    common.Config.set_normalization_profile(100, profile)
    data100 = MCVRPPDTWDataset(num_samples=100, graph_size=100, seed=2026111901)
    report100 = read(ROOT/"experiments/lazy_v4_shared_baselines_20261116/formal_v3/results/REPORT.json")
    rows100 = compare(data100, [(r["insertion_actions"],r["insertion"]["cost"]) for r in report100["rows"]],
                      common.parameters(common.Config), profile, 100)
    summary = {}
    for n, rows in [(50, rows50), (100, rows100)]:
        summary[n] = dict(cases=len(rows), exact_actions=sum(r["actions_equal"] for r in rows),
                          maximum_abs_objective_delta=max(abs(r["objective_delta"]) for r in rows),
                          min_completed_delta=min(r["completed_delta"] for r in rows),
                          max_completed_delta=max(r["completed_delta"] for r in rows))
    with out.open("x") as f:
        json.dump(dict(status="passed", scope="route and objective agreement, no timing claim",
                       summary=summary, n50=rows50, n100=rows100), f, indent=2)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)
