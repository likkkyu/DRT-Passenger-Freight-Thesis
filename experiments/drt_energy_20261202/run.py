"""Road N50, fixed-service energy reoptimization and passenger-only reference."""
import json
import random
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"shenzhen_low_carbon_20261119"))
from run_matched_counterfactual import (DEFAULT_POOL, DEFAULT_MANIFEST, DEFAULT_PLAN, RoadRouteEngine,
                                        subset_sample, remap_routes, audit_routes, digest, make_start, solve, served)

def read(path):
    return json.loads(path.read_text())

def service(engine, routes, original):
    data, cfg = engine.s, engine.c
    passengers = {}
    for route in routes:
        prev = 0
        t = max(cfg["OPERATION_START"],data["time_windows"][route[0]-1][0]-engine.travel[0][route[0]])
        pickups = {}
        for node in route:
            j = node-1
            start = max(t+engine.travel[prev][node], data["time_windows"][j][0])
            t = start+cfg["SERVICE_TIME"]
            if data["node_type"][j]==1:
                if node<=engine.n:
                    pickups[node]=(t,60*(start-data["time_windows"][j][0]))
                else:
                    order=node-engine.n
                    finish, wait=pickups[order]
                    passengers[original[order-1]]=[wait,60*(start-finish)]
            prev=node
    return passengers

def optimize(sample, keep, routes, config, profile, w):
    sub=subset_sample(sample,keep)
    engine=RoadRouteEngine(sub,dict(config,ALPHA_ENERGY=w),profile,vehicles=9)
    initial=remap_routes(routes,keep,50)
    ans=solve(engine,initial,1234,.5,1000)
    seq=ans["routes"]
    chk=audit_routes(sub,seq,engine.c,vehicles=9)
    assert chk["valid"] and served(seq,engine.n)==list(range(len(keep)))
    cost=engine.cost(seq)
    assert cost["objective"]<=engine.cost(initial)["objective"]+1e-8
    return dict(routes=seq, keep=keep, cost=cost, initial=engine.cost(initial),
                passengers=service(engine,seq,keep),seconds=ans["seconds"])

def main():
    torch.set_num_threads(1)
    out=HERE/"formal"
    out.mkdir(exist_ok=False)
    plan=read(DEFAULT_PLAN)
    cfg, profile=plan["physical_config"],plan["normalization_profile"]
    assert digest(DEFAULT_POOL)==read(DEFAULT_MANIFEST)["sha256"] and cfg["ELECTRICITY_PRICE"]==1
    pool=torch.load(DEFAULT_POOL,weights_only=True)["data"]
    indices=sorted(random.Random(26120291).sample(range(len(pool)),32))
    folder=DEFAULT_POOL.parent/"road_native_formal_test_v1_neural_lns3s_model1234_search1234"
    protocol=dict(indices=indices,source=digest(Path(__file__)),pool=digest(DEFAULT_POOL),config=cfg,profile=profile,
                  neural_seed=1234, weights=[0,1,2], cap=9, lns_seconds=.5, search_seed=1234,
                  primary="within frozen DRL accepted set, paired energy at weight 2 minus 0",
                  secondary="insertion within its own accepted set; open demand passenger-only versus shared insertion with equal additional LNS budget",
                  archive_hash={i:digest(folder/f"instance_{i:03}.json") for i in indices})
    (out/"protocol.json").write_text(json.dumps(protocol,indent=2))
    for i in indices:
        sample=pool[i]
        full=RoadRouteEngine(sample,cfg,profile,vehicles=9)
        neural=read(folder/f"instance_{i:03}.json")["neural"]["routes"]
        starts={"neural":neural,"insertion":make_start(full)}
        arms=[(a,w) for a in starts for w in (0,1,2)]
        random.Random(26120292+i).shuffle(arms)
        result={}
        for arm,w in arms:
            routes=starts[arm]
            keep=served(routes,50)
            result[f"{arm}_{w}"]=optimize(sample,keep,routes,cfg,profile,w)
        pax=[j for j in range(50) if full.s["node_type"][j]==1]
        for arm,ids in (("shared",list(range(50))),("pax",pax)):
            sub=subset_sample(sample,ids)
            engine=RoadRouteEngine(sub,cfg,profile,vehicles=9)
            initial=make_start(engine)
            ans=solve(engine,initial,1234,.5,1000)
            seq=ans["routes"]
            assert audit_routes(sub,seq,cfg,vehicles=9)["valid"]
            result[arm]=dict(routes=seq,keep=ids,cost=engine.cost(seq),passengers=service(engine,seq,ids))
        (out/f"scene_{i:03}.json").write_text(json.dumps(result,allow_nan=False))
        print(i,flush=True)

if __name__=="__main__":
    main()
