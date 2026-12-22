from pathlib import Path
import sys,json
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'drt_energy_20261202'))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine,service,audit_routes,solve,subset_sample,remap_routes
torch.set_num_threads(1)
base=here.parent/'drt_energy_20261202/formal'
p=read(base/'protocol.json')
assert digest(DEFAULT_POOL)==p['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
rows=[]
for i in p['indices']:
 s=pool[i]
 old=read(base/f'scene_{i:03}.json')['pax']
 ids=old['keep']
 ref=[tuple(ids[(v-1)%len(ids)]+1+50*(v>len(ids)) for v in r) for r in old['routes']]
 e=RoadRouteEngine(s,p['config'],p['profile'],vehicles=9)
 original=service(e,ref,list(range(50)))
 keep=sorted(list(original)+[j for j in range(50) if e.s['node_type'][j]!=1])
 needed={keep.index(j)+1 for j in original}
 sub=subset_sample(s,keep)
 for b,h in [(0,999),(3,999),(5,999),(10,999),(999,0),(999,5),(999,10),(999,15)]:
  class Engine(RoadRouteEngine):
   def _route(self,nodes):
    v=super()._route(nodes)
    if v is not None:
     ts=service(self,[nodes],keep)
     if any(w-original[j][0]>b+.006 or u-original[j][1]>h+.006 for j,(w,u) in ts.items()):return None
    return v
   def cost(self,routes,strict=True):
    c=super().cost(routes,strict)
    if c is not None:
     pickup={x for r in routes for x in r if x<=self.n}
     c['objective']=1e6*len(needed-pickup)+1e4*(self.n-len(pickup))+c['energy']
    return c
  eng=Engine(sub,p['config'],p['profile'],vehicles=9)
  ans=solve(eng,remap_routes(ref,keep,50),1234,.5,1000)
  routes=[[keep[(v-1)%len(keep)]+1+50*(v>len(keep)) for v in r] for r in ans['routes']]
  assert audit_routes(s,routes,p['config'],vehicles=9)['valid']
  ts=service(e,routes,list(range(50)))
  assert set(ts)==set(original)
  delta=np.array([[max(0,w-original[j][0]),max(0,u-original[j][1])] for j,(w,u) in ts.items()])
  assert (delta.max(0)<=np.array([b,h])+.006).all()
  rows.append(dict(scene=i,b=b,h=h,cargo=e.cost(routes)['completed']-len(ts),trips=len(routes),delay=delta.mean(0).tolist(),maxima=delta.max(0).tolist(),routes=routes,iterations=ans['iterations'],seconds=ans['seconds']))
 (here/'joint.json').write_text(json.dumps(rows))
