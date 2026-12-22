"""Replay complete road scenarios, pair observations within each scene."""
from run import HERE, DEFAULT_POOL, DEFAULT_PLAN, audit_routes, digest, read, subset_sample, RoadRouteEngine, service
import json
import numpy as np
import torch

out=HERE/"formal"
p=read(out/"protocol.json")
assert digest(DEFAULT_POOL)==p["pool"] and digest(HERE/"run.py")==p["source"]
samples=torch.load(DEFAULT_POOL,weights_only=True)["data"]
plan=read(DEFAULT_PLAN)
data=[]
delta={}
def add(label,x):
    delta.setdefault(label,[]).append(float(x))
for i in p["indices"]:
    rows=read(out/f"scene_{i:03}.json")
    sample=samples[i]
    assert len(rows)==8
    for key,r in rows.items():
        sub=subset_sample(sample,r["keep"])
        w=int(key[-1]) if key[-1].isdigit() else 1
        c=dict(p["config"],ALPHA_ENERGY=w)
        e=RoadRouteEngine(sub,c,p["profile"],vehicles=9)
        assert audit_routes(sub,r["routes"],c,vehicles=9)["valid"]
        calc=e.cost(r["routes"])
        assert all(abs(calc[k]-v)<1e-7 for k,v in r["cost"].items())
        assert service(e,r["routes"],r["keep"])=={int(k):v for k,v in r["passengers"].items()}
        if key[-1].isdigit():
            assert calc["completed"]==len(r["keep"]) and r["keep"]==rows[key[:-1]+"0"]["keep"]
    for fam in ("neural","insertion"):
        for w in (0,1,2):
            r=rows[f"{fam}_{w}"]
            for k in ("energy","distance","vehicles"):
                add(f"{fam}_{w}_{k}",r["cost"][k])
            for j,k in enumerate(("pickup","ride")):
                add(f"{fam}_{w}_{k}",np.mean(list(r["passengers"].values()),axis=0)[j])
        add(f"{fam}_energy_2minus0",rows[f"{fam}_2"]["cost"]["energy"]-rows[f"{fam}_0"]["cost"]["energy"])
    shared,only=rows["shared"]["passengers"],rows["pax"]["passengers"]
    common=shared.keys() & only.keys()
    assert common
    for key,r in (("shared",shared),("pax",only)):
        add(key+"_served",len(r))
        add(key+"_rate",100*len(r)/len(rows["pax"]["keep"]))
        add(key+"_unique",len(r.keys()-common))
    add("freight_shared",rows["shared"]["cost"]["completed"]-len(shared))
    for j,k in enumerate(("pickup","ride")):
        differences=[shared[x][j]-only[x][j] for x in sorted(common)]
        add("common_"+k,np.mean(differences))
        for key,r in (("shared",shared),("pax",only)):
            add(key+"_"+k+"_p90",np.percentile([r[x][j] for x in common],90))
    data.append(i)
rng=np.random.default_rng(26120293)
ix=rng.integers(len(data),size=(20000,len(data)))
summary={}
for k,v in delta.items():
    a=np.asarray(v)
    summary[k]=[a.mean(),*np.quantile(a[ix].mean(axis=1),[.025,.975])]
(out/"analysis.json").write_text(json.dumps(summary,indent=2))
print(len(data),"paired scenes independently replayed")
