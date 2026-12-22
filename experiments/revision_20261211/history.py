from pathlib import Path
import sys,numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'drt_energy_20261202'))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine,service,audit_routes
p=read(here.parent/'drt_energy_20261202/formal/protocol.json')
assert digest(DEFAULT_POOL)==p['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
joint=read(here.parent/'ch4_20261210/joint.json')
answers=[]
for scene in read(here.parent/'ch4_factorial_20261211/runs.json')[::4]:
    i=scene['scene']
    s=pool[i]
    e=RoadRouteEngine(s,p['config'],p['profile'],vehicles=9)
    ref=service(e,scene['ref'],list(range(50)))
    old=read(here.parent/f'drt_pickup_promise_20261203/formal/scene_{i:03}.json')
    records=[]
    for r in [v['shared']['routes'] for v in old.values()]+[v['routes'] for v in joint if v['scene']==i]:
        assert audit_routes(s,r,p['config'],vehicles=9)['valid']
        ts=service(e,r,list(range(50)))
        assert ts.keys()==ref.keys()
        records.append((e.cost(r)['completed']-len(ts),max(ts[j][0]-ref[j][0] for j in ts)))
    assert records[0][1]<=.006001 and len(records)==12
    answers.append([records[0][0]]+[max(c for c,t in records if t<=b+.006001) for b in (0,3,5,10)])
print(np.mean(answers,axis=0))
