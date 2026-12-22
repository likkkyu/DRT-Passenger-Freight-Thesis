"""Post hoc constructive witnesses for unmatched positive-freight comparisons."""
import json
from pathlib import Path
import run
from run import base
here=Path(__file__).resolve().parent
prior=base.HERE/"formal"
cfg=base.read(prior/"protocol.json")
pool=base.torch.load(base.DEFAULT_POOL,weights_only=True)["data"]
out={}
details={}
for k in ("0","5","10","None"):
    diff=[]
    for i in cfg["indices"]:
        row=base.read(here/f"formal/scene_{i:03}.json")[k]
        if not row["cargo"]:continue
        r=row["shared"]
        s=pool[i]
        ref=base.read(prior/f"scene_{i:03}.json")["pax"]
        pax=ref["keep"]
        def restore(routes,ids):
            return [[ids[(x-1)%len(ids)]+1+(50 if x>len(ids) else 0) for x in route] for route in routes]
        seq=restore(ref["routes"],pax)
        freight=[j for j in r["accepted"] if s["node_type"][j]!=1]
        sub=base.subset_sample(s,freight)
        eng=base.RoadRouteEngine(sub,cfg["config"],cfg["profile"],vehicles=9-len(seq))
        seq+=restore(base.make_start(eng),freight)
        if base.served(seq,50)!=r["accepted"]:
            if "separate" not in row:continue
            seq=row["separate"]["routes"]
        e=base.RoadRouteEngine(s,cfg["config"],cfg["profile"],vehicles=9)
        assert base.audit_routes(s,seq,e.c,vehicles=9)["valid"] and base.served(seq,50)==r["accepted"]
        assert all(len({e.s["node_type"][j-1] for j in route})==1 for route in seq)
        times=base.service(e,seq,list(range(50)))
        assert all(k=="None" or v[0]-ref["passengers"][str(j)][0]<=float(k)+.006001 for j,v in times.items())
        diff.append(e.cost(seq)["energy"]-r["cost"]["energy"])
        details[f"{k}_{i}"]=seq
    out[k]=[len(diff),sum(diff)/len(diff) if diff else None]
(here/"formal/extra_matches.json").write_text(json.dumps(dict(summary=out,witness=details)))
print(out)
