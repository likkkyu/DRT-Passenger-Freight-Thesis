"""Passenger-preserving insertion and matched homogeneous-route search on road scenarios."""
from pathlib import Path
import sys,json,random
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"drt_energy_20261202"))
# Import by file name to avoid this runner shadowing the previous run.py.
import importlib.util
spec=importlib.util.spec_from_file_location("drt_base",HERE.parent/"drt_energy_20261202/run.py")
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
from run_matched_counterfactual import served

def main():
    base.torch.set_num_threads(1)
    prior=base.HERE/"formal"
    p=base.read(prior/"protocol.json")
    pool=base.torch.load(base.DEFAULT_POOL,weights_only=True)["data"]
    assert base.digest(base.DEFAULT_POOL)==p["pool"]
    out=HERE/"formal"
    out.mkdir(exist_ok=False)
    plan=dict(indices=p["indices"],pool=p["pool"],base_sha={i:base.digest(prior/f"scene_{i:03}.json") for i in p["indices"]},
              source=base.digest(Path(__file__)),budgets=[0,5,10,None],seconds=.5,seed=1234,
              primary="paired cargo count unlimited minus zero, all scenes; secondary per-tier paired mean separated minus shared kWh among matches")
    (out/"protocol.json").write_text(json.dumps(plan,indent=2))
    for i in p["indices"]:
        s=pool[i]; prior_row=base.read(prior/f"scene_{i:03}.json")["pax"]
        pax_ids=prior_row["keep"]
        def restore(routes,ids):
            n=len(ids)
            return [tuple(ids[(x-1)%n]+1+(50 if x>n else 0) for x in r) for r in routes]
        initial=restore(prior_row["routes"],pax_ids)
        targets={int(j):v[0] for j,v in prior_row["passengers"].items()}
        cargo=[j for j in range(50) if s["node_type"][j]!=1]
        ids=sorted([*targets,*cargo])
        rows={}
        for b in plan["budgets"]:
            tight=dict(s,time_windows=s["time_windows"].double().clone())
            if b is not None:
                for j,v in targets.items():
                    tight["time_windows"][j,1]=min(float(tight["time_windows"][j,1]),float(s["time_windows"][j,0])+(v+b)/60)
            sub=base.subset_sample(tight,ids)
            # Route search can drop passengers in intermediate plans. Keep only complete
            # passenger-preserving incumbents; primary score rewards completed cargo first.
            required={ids.index(j)+1 for j in targets}
            def search(separate,start,subset,original):
                class Engine(base.RoadRouteEngine):
                    def route(self,nodes):
                        if separate and len({self.s["node_type"][x-1] for x in nodes})>1:return None
                        return super().route(nodes)
                    def cost(self,routes,strict=True):
                        c=super().cost(routes,strict)
                        if c is not None:
                            pickups={x for r in routes for x in r if x<=self.n}
                            c=dict(c,objective=(len(needed-pickups)*1000000+(self.n-len(pickups))*10000+c["energy"]))
                        return c
                needed={original.index(j)+1 for j in targets}
                eng=Engine(subset,p["config"],p["profile"],vehicles=9)
                res=base.solve(eng,start,1234,.5,1000)
                seq=res["routes"]
                assert base.audit_routes(subset,seq,p["config"],vehicles=9)["valid"]
                assert needed.issubset({x for r in seq for x in r if x<=eng.n})
                return restore(seq,original)
            routes=search(False,base.remap_routes(initial,ids,50),sub,ids)
            def metrics(routes):
                eng=base.RoadRouteEngine(s,p["config"],p["profile"],vehicles=9)
                assert base.audit_routes(s,routes,p["config"],vehicles=9)["valid"]
                times=base.service(eng,routes,list(range(50)))
                assert set(times)==set(targets)
                delays=[max(0.,times[j][0]-v) for j,v in targets.items()]
                assert b is None or max(delays)<=b+.006001
                return dict(routes=routes,accepted=served(routes,50),cost=eng.cost(routes),max_delay=max(delays),p90=float(base.np.percentile(delays,90)))
            a=metrics(routes)
            freight=set(a["accepted"])-set(targets)
            row=dict(shared=a,cargo=len(freight),status="under_four" if 0<len(freight)<4 else "unmatched")
            if not freight:
                row.update(separate=metrics(initial),status="matched")
            elif len(freight)>=4:
                fixed=a["accepted"]
                matched=base.subset_sample(tight,fixed)
                # Passenger baseline plus cargo-only moves, subject to the original total cap.
                seq=search(True,base.remap_routes(initial,fixed,50),matched,fixed)
                other=metrics(seq)
                if other["accepted"]==fixed:
                    assert all(len({int(s["node_type"][x-1]) for x in r})==1 for r in seq)
                    row.update(separate=other,status="matched")
            rows[str(b)]=row
        (out/f"scene_{i:03}.json").write_text(json.dumps(rows,allow_nan=False))
        print(i,flush=True)
if __name__=="__main__":main()
