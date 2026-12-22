"""Replay two first-trip organizations on identical passenger and freight commitments."""
from pathlib import Path
import json
import torch
from audit_dynamic_events import audit_dynamic_log
from dynamic_events import DynamicSimulator
from verify_dynamic_trip_ledger import verify_trip_ledger
from threshold_model import ThresholdEngine
from analyze_reserved_start_factorial import OUT, ARCHIVE, estimate
import numpy as np


def common_plans(initial, engine):
    ids = set.intersection(*[{x for r in plan for x in r if x <= 50} for plan in initial])
    while True:
        trimmed = []
        for plan in initial:
            routes = [[x for x in r if (x-1)%50+1 in ids] for r in plan]
            trimmed.append([r for r in routes if len(r)>=8 and engine.route(r) is not None])
        retained = set.intersection(*[{x for r in plan for x in r if x<=50} for plan in trimmed])
        if retained == ids:
            return trimmed, ids
        ids = retained


def main():
    cases = torch.load(ARCHIVE/"cases.pt",weights_only=True)["data"]
    p = json.loads((OUT/"protocol.json").read_text())
    results = []
    for i,sample in enumerate(cases):
        raw = json.loads((OUT/f"scene_{i:03}.json").read_text())
        scene = json.loads((ARCHIVE/f"synthetic_{i:03}.json").read_text())
        releases = {int(k):v for k,v in scene["releases"].items()}
        deadlines = {int(k):v for k,v in scene["deadlines"].items()}
        engine = ThresholdEngine(sample,p["physical_config"],p["profile"],4,vehicles=5)
        starts = [next(r["routes"] for r in raw if r["constructor"]==k) for k in ("trained","insertion")]
        matched, ids = common_plans(starts,engine)
        row = dict(instance=i, retained_orders=sorted(ids), routes=matched, completed=[])
        for routes in matched:
            assert {x for r in routes for x in r if x<=50} == ids
            for policy in ("insertion","resequence"):
                sim = DynamicSimulator(engine,releases,routes+[()]*(5-len(routes)),policy,
                    minimum_orders=4,turnaround=5,answer_deadlines=deadlines,admission="hold_50",
                    scheduling="earliest",plan_pool_size=1,wait_for_initial_pickup=True)
                log = sim.run()
                audit = audit_dynamic_log(engine,releases,log,5,minimum_orders=4,
                                          turnaround=5,answer_deadlines=deadlines)
                assert verify_trip_ledger(log,50)[1] == len(audit["delivered"])
                row["completed"].append(sum(releases[o]>0 for o in audit["delivered"]))
        results.append(row)
    data = np.array([r["completed"] for r in results])
    interaction = data[:,1]-data[:,0]-data[:,3]+data[:,2]
    draws = np.random.default_rng(261204).integers(0,len(results),(20000,len(results)))
    result = dict(scenes=results, means=data.mean(axis=0).tolist(),
                  empty=sum(not r["retained_orders"] for r in results),
                  retained_mean=np.mean([len(r["retained_orders"]) for r in results]),
                  interaction=estimate(interaction,draws))
    (OUT/"matched.json").write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k!="scenes"})


if __name__ == "__main__":
    main()
