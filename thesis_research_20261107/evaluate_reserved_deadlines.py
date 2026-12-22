"""Paired deadline-only intervention on waiting, prebooked first trips."""

import json
from pathlib import Path

import numpy as np
import torch

from analyze_reserved_start_factorial import ARCHIVE, OUT, estimate
from audit_dynamic_events import audit_dynamic_log
from dynamic_events import DynamicSimulator, EPS
from dynamic_suffix import VehicleState, SuffixPlan, replay_suffix, insertion_options
from threshold_model import ThresholdEngine
from verify_dynamic_trip_ledger import verify_trip_ledger


def times(certificate, n):
    return {
        node: start if node <= n else arrival
        for node, start, arrival in zip(
            certificate.nodes, certificate.starts, certificate.arrivals
        )
    }


class ReservedTrial(DynamicSimulator):
    def __init__(self, *args, intervene, **kwargs):
        self.intervene = intervene
        self.probes = []
        super().__init__(*args, **kwargs)

    def _decision_epoch(self, now):
        super()._decision_epoch(now)
        for order in sorted(self.requests):
            if (
                self.requests[order].status != "released"
                or abs(now - self.answer_deadlines[order]) > EPS
            ):
                continue
            candidates = []
            waiting = 0
            for v in self.vehicles.values():
                if v.phase != "reserved_at_depot" or v.trip_departure <= now + EPS:
                    continue
                waiting += 1
                state = VehicleState(
                    v.vehicle_id,
                    0,
                    v.trip_departure,
                    v.trip_departure,
                    required=tuple(sorted(v.required)),
                )
                plan = SuffixPlan(None, None, tuple(v.remaining))
                old = times(
                    replay_suffix(self.engine, state, plan, self.minimum_orders),
                    self.engine.n,
                )
                for returned, distance, route, cert in insertion_options(
                    self.engine, state, plan, order, self.minimum_orders
                ):
                    new = times(cert, self.engine.n)
                    if all(new[node] <= target + EPS for node, target in old.items()):
                        candidates.append(
                            (returned, distance, v.vehicle_id, route, cert, False)
                        )
            self.probes.append(
                dict(time=now, order=order, waiting=waiting, feasible=bool(candidates))
            )
            if self.intervene and candidates:
                self._commit_candidate(
                    now, order, sorted(candidates, key=lambda c: c[:4])
                )


def main():
    config = json.loads((OUT / "protocol.json").read_text())
    data = torch.load(ARCHIVE / "cases.pt", weights_only=True)["data"]
    results = []
    for i, sample in enumerate(data):
        arms = json.loads((OUT / f"scene_{i:03}.json").read_text())
        scene = json.loads((ARCHIVE / f"synthetic_{i:03}.json").read_text())
        releases, deadlines = [
            {int(k): v for k, v in scene[name].items()}
            for name in ("releases", "deadlines")
        ]
        for arm in arms:
            for intervene in (False, True):
                engine = ThresholdEngine(
                    sample, config["physical_config"], config["profile"], 4, vehicles=5
                )
                routes = arm["routes"] + [()] * (5 - len(arm["routes"]))
                sim = ReservedTrial(
                    engine,
                    releases,
                    routes,
                    arm["policy"],
                    minimum_orders=4,
                    turnaround=5,
                    answer_deadlines=deadlines,
                    admission="hold_50",
                    plan_pool_size=1,
                    scheduling="earliest",
                    wait_for_initial_pickup=True,
                    intervene=intervene,
                )
                log = sim.run()
                if not intervene:
                    assert log == arm["log"], (i, arm["policy"])
                audit = audit_dynamic_log(
                    engine,
                    releases,
                    log,
                    5,
                    minimum_orders=4,
                    turnaround=5,
                    answer_deadlines=deadlines,
                )
                trips, delivered = verify_trip_ledger(log, 50)
                assert delivered == len(audit["delivered"])
                # Compare initial passenger pickup starts with their original scenario-specific schedule.
                original = {
                    e["order"]
                    for e in log
                    if e["event"] == "accept"
                    and e.get("initial")
                    and engine.s["node_type"][e["order"] - 1] == 1
                }
                pickups = {
                    e["node"]: e["start"]
                    for e in log
                    if e["event"] == "service" and e["node"] in original
                }
                assert pickups.keys() == original
                results.append(
                    dict(
                        scene=i,
                        constructor=arm["constructor"],
                        policy=arm["policy"],
                        intervene=intervene,
                        probes=sim.probes,
                        trips=trips,
                        dynamic=sum(releases[o] > 0 for o in audit["delivered"]),
                        total=delivered,
                        pickups=pickups,
                    )
                )
    draws = np.random.default_rng(261205).integers(0, len(data), (20000, len(data)))
    summary = []
    for constructor in ("trained", "insertion"):
        for policy in ("insertion", "resequence"):
            rows = [
                r
                for r in results
                if r["constructor"] == constructor and r["policy"] == policy
            ]
            base, trial = rows[::2], rows[1::2]
            assert (
                [r["scene"] for r in base]
                == [r["scene"] for r in trial]
                == list(range(len(data)))
            )
            probes = [p for r in base for p in r["probes"]]
            delta = [b["dynamic"] - a["dynamic"] for a, b in zip(base, trial)]
            shifts = [
                np.mean([b["pickups"][o] - t for o, t in a["pickups"].items()])
                for a, b in zip(base, trial)
            ]
            summary.append(
                dict(
                    constructor=constructor,
                    policy=policy,
                    deadlines=len(probes),
                    waiting=sum(p["waiting"] > 0 for p in probes),
                    feasible=sum(p["feasible"] for p in probes),
                    dynamic_gain=estimate(delta, draws),
                    pickup_change=estimate(shifts, draws),
                )
            )
    target = Path(__file__).with_name("reserved_deadline_results_20261205.json")
    target.write_text(
        json.dumps(dict(summary=summary, trajectories=results), ensure_ascii=False)
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
