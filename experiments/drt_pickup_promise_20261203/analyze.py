"""Independent constraint replay, paired bootstrap and match coverage."""
import json
from pathlib import Path
import numpy as np
import run
from collections import Counter
base=run.base
here=Path(__file__).resolve().parent
out=here/"formal"
p=base.read(out/"protocol.json")
assert base.digest(here/"run.py")==p["source"]
pool=base.torch.load(base.DEFAULT_POOL,weights_only=True)["data"]
prior=base.HERE/"formal"
cfg=base.read(prior/"protocol.json")
groups={k:[] for k in ["0","5","10","None"]}
for i in p["indices"]:
    s=pool[i]
    eng=base.RoadRouteEngine(s,cfg["config"],cfg["profile"],vehicles=9)
    ref=base.read(prior/f"scene_{i:03}.json")["pax"]["passengers"]
    assert base.digest(prior/f"scene_{i:03}.json")==p["base_sha"][str(i)]
    for k,v in base.read(out/f"scene_{i:03}.json").items():
        for arm in ("shared","separate"):
            if arm not in v:continue
            r=v[arm];routes=r["routes"]
            assert base.audit_routes(s,routes,eng.c,vehicles=9)["valid"]
            assert base.served(routes,50)==r["accepted"]==v["shared"]["accepted"]
            assert abs(eng.cost(routes)["energy"]-r["cost"]["energy"])<1e-8
            pax=base.service(eng,routes,list(range(50)))
            assert set(pax)==set(map(int,ref))
            d=[max(0.,a[0]-ref[str(j)][0]) for j,a in pax.items()]
            assert abs(max(d)-r["max_delay"])<1e-8 and (k=="None" or max(d)<=float(k)+.006001)
            assert abs(np.percentile(d,90)-r["p90"])<1e-8
            assert len(r["accepted"])-len(pax)==v["cargo"]
            if arm=="separate":assert all(len({eng.s["node_type"][x-1] for x in route})==1 for route in routes)
        groups[k].append(v)
rng=np.random.default_rng(261203)
def summary(v):
    if not len(v):return None
    a=np.array(v);draw=rng.choice(a,(20000,len(a))).mean(axis=1)
    return [float(a.mean()),*np.quantile(draw,[.025,.975]).tolist()]
def diff(r):return r["separate"]["cost"]["energy"]-r["shared"]["cost"]["energy"]
common=[i for i in range(len(p["indices"])) if all(rows[i]["status"]=="matched" for rows in groups.values())]
result={"common_n":len(common),"tiers":{}}
for k,rows in groups.items():
    matched=[r for r in rows if r["status"]=="matched"]
    result["tiers"][k]=dict(cargo=summary([r["cargo"] for r in rows]),status=dict(Counter(r["status"] for r in rows)),
                            p90=np.mean([r["shared"]["p90"] for r in rows]),max=max(r["shared"]["max_delay"] for r in rows),
                            energy=summary([diff(r) for r in matched]),common_energy=summary([diff(rows[i]) for i in common]),
                            matched_with_freight=sum(r["cargo"]>0 for r in matched))
result["primary"]=summary([a["cargo"]-b["cargo"] for a,b in zip(groups["None"],groups["0"])])
(out/"analysis.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,ensure_ascii=False))
# Same observed routes evaluated at every permissible bound: distinguishes
# finite search variation from the physical nesting of the feasible sets.
for k in groups:
    bound=float("inf") if k=="None" else float(k)
    attainable=[]
    for idx in range(len(p["indices"])):
        options=[rs[idx] for rs in groups.values() if rs[idx]["shared"]["max_delay"]<=bound+.006001]
        attainable.append(max(r["cargo"] for r in options))
    result["tiers"][k]["pooled_feasible_cargo"]=float(np.mean(attainable))
(out/"analysis.json").write_text(json.dumps(result,indent=2))
