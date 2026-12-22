"""Replay archived paths and all unique witness plans using the formal cost implementation."""
from run import *
import torch
sys.path.insert(0,str(P.parent/'drl_canonical_audit_20261115'))
import audit_common as ac,timing_candidate
from route_engine import RouteEngine
timing_candidate.install()
cfg=ac.parameters(ac.Config)
out,inp,res,timing=map(Path,sys.argv[1:])
out.mkdir()
def csvrows(path):
    with path.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def tag(z):return tuple(int(z[k])for k in ('n','e','i','draw'))
def pack(trips):return tuple(tuple(r)for r in trips)
def clock(s,trips):
    w=s['time_windows'];xy=[s['depot']]+s['loc']
    leg=lambda a,b:math.dist(xy[a],xy[b])*.4
    result=[]
    for r in trips:
        start=t=max(10,w[r[0]-1][0]-leg(0,r[0]));a=0
        for b in r:
            t=max(t+leg(a,b),w[b-1][0])+.05;a=b
        result.append(60*(t+leg(a,0)-start))
    return result
effects={tag(r):r for r in csvrows(timing/'effects.csv')}
search={tag(r):r for r in csvrows(res/'cases.csv')}
rows=[];prev=[]
for n in (100,200):
    xs=load(inp/f'x{n}.json');data=load(inp/f'a{n}.json')
    profile=data[0]['p'];ac.Config.set_normalization_profile(n,profile)
    engines={};paths=[]
    for z in data:
        s=xs[z['i']];t,_=parse(z);k=tag(z)
        if z['i'] not in engines:engines[z['i']]=RouteEngine(s,cfg,profile)
        engine=engines[z['i']]
        durations=clock(s,t)
        assert abs(max(durations)-float(z['prior']['trip_minutes']))<1e-7
        raw=engine.cost(t,strict=False)
        assert raw is not None
        paths.append((z,'history',z['actions'],raw,durations))
        if k not in search:continue
        seen=set()
        for kind in ('all','pax','any'):
            u=search[k]
            if u[kind+'_valid']!='pass':continue
            routes=t[:-1]+[json.loads(u[kind+'_route'])]
            key=pack(routes)
            if key in seen:continue
            seen.add(key)
            verdict,v=check(s,routes);assert verdict=='pass'
            raw=engine.cost(routes)
            assert raw and abs(model.legacy(v,profile)-raw['objective'])<1e-5
            a=finish(n,routes)
            audit=ac.audit(s,a,ac.audit_config(cfg,n,(n+5)//6))
            assert not audit['violations'] and not audit['unfulfilled']
            paths.append((z,kind,a,raw,clock(s,routes)))
    batch={k:torch.tensor([xs[z['i']][k]for z,*_ in paths],dtype=torch.float32) for k in xs[0]if k not in ('pd_pair_mask','pickup_delivery_pairs')}
    batch['n_orders']=n
    acts=torch.nn.utils.rnn.pad_sequence([torch.tensor(a) for _,_,a,*_ in paths],batch_first=True)
    J,d=ac.MCVRPPDTW.get_costs(batch,acts,return_details=True)
    for j,(z,kind,a,r,durations) in enumerate(paths):
        def val(k):return float(d[k][j])
        errs=dict(km=abs(r['distance']-val('total_distance')),energy=abs(r['energy']-val('energy_cost_raw')),cargo=abs(r['cargo_delay_cost']-val('cargo_delay_cost_raw')))
        assert val('trip_overtime_penalty')==0 and max(durations)<=180+1e-8
        assert max(errs.values())<.02,(tag(z),errs)
        if kind=='history':
            h=effects[tag(z)]
            assert abs(float(h['both_km'])-val('total_distance'))<.001
            prev.append(dict(**{k:z[k]for k in ('n','e','i','draw')},first=durations[0],trips=len(durations),max_minutes=max(durations),
                km=val('total_distance'),v4_energy=val('energy_cost_raw'),lag_minus_v4=float(h['both_energy'])-val('energy_cost_raw'),
                old_minus_v4=float(h['old_energy'])-val('energy_cost_raw'),v4_ot=val('trip_overtime_penalty'),**{'err_'+k:v for k,v in errs.items()}))
        else:
            delta=abs(float(J[j])-r['objective']);assert delta<.02
            rows.append(dict(**{k:z[k]for k in ('n','e','i','draw')},kind=kind,err_J=delta,**errs))
table(out,'witnesses',rows);table(out,'old',prev)
print(len(rows),len(prev))
