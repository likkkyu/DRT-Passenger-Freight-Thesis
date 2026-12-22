"""Whole-pipeline comparator on the same open road requests, default energy weight."""
import json
import random
import time
from run import (HERE, DEFAULT_POOL, DEFAULT_PLAN, read, RoadRouteEngine, make_start, solve,
                 torch, digest, audit_routes)
from evaluate_frozen_road_neural_lns import (build_model, split_actions, Config, MCVRPPDTW,
                                             MODEL_KEYS, STATE_KWARGS, ROOT, default_collate)

def main():
    torch.set_num_threads(1)
    data=torch.load(DEFAULT_POOL,weights_only=True)["data"]
    frozen=read(HERE/"formal/protocol.json")
    plan=read(DEFAULT_PLAN)
    profile=plan["normalization_profile"]
    cfg=plan["physical_config"]
    Config.set_normalization_profile(50,profile)
    lock=read(DEFAULT_POOL.parent/"road_native_model_lock_v1.json")
    spec=next(item for item in lock["models"] if item["initial_model_seed"]==1234)
    path=ROOT/spec["checkpoint"]
    assert digest(path)==spec["checkpoint_sha256"]
    ck=torch.load(path,map_location="cpu",weights_only=False)
    model=build_model(ck)
    model.load_state_dict(ck["model_state_dict"])
    model.eval()
    model.set_decode_type("greedy")
    def initial(sample,engine,arm):
        if arm=="insertion":
            return make_start(engine)
        batch=default_collate([{k:sample[k] for k in MODEL_KEYS}])
        with torch.no_grad():
            _,_,seq=model(batch,return_pi=True,state_kwargs=STATE_KWARGS)
        cleaned,_=MCVRPPDTW._sanitize_underfilled_dispatches(seq,50)
        return split_actions(cleaned[0].tolist(),50)
    out=HERE/"equal_time"
    out.mkdir(exist_ok=False)
    budget=3.
    (out/"protocol.json").write_text(json.dumps(dict(indices=frozen["indices"],budget=budget,
        checkpoint=spec["checkpoint_sha256"],seed=1234,source=digest(HERE/"equal_time.py"),
        boundary="engine setup, fresh construction, and search. Late search falls back to timely initial; no timely plan scores zero. Audits outside."),indent=2))
    warm=next(i for i in range(len(data)) if i not in frozen["indices"])
    for arm in ("neural","insertion"):
        initial(data[warm],RoadRouteEngine(data[warm],cfg,profile,vehicles=9),arm)
    for i in frozen["indices"]:
        arms=["neural","insertion"]
        random.Random(27002+i).shuffle(arms)
        rows={}
        for arm in arms:
            sample=data[i]
            start=time.monotonic()
            engine=RoadRouteEngine(sample,cfg,profile,vehicles=9)
            routes=initial(sample,engine,arm)
            elapsed=time.monotonic()-start
            timely=elapsed<=budget
            chosen=routes if timely else []
            remaining=budget-elapsed-.025
            if remaining>.02:
                candidate=solve(engine,routes,1234,remaining,1000)
                if time.monotonic()-start<=budget:
                    chosen=candidate["routes"]
            wall=time.monotonic()-start
            audit=audit_routes(sample,chosen,cfg,vehicles=9)
            assert audit["valid"] and engine.cost(chosen)["completed"]==audit["completed"]
            rows[arm]=dict(routes=chosen,initial=engine.cost(routes),timely=timely,
                           cost=engine.cost(chosen),construction_seconds=elapsed,wall_seconds=wall)
        (out/f"scene_{i:03}.json").write_text(json.dumps(rows))
if __name__=="__main__":
    main()
