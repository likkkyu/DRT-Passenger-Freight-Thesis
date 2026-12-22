"""Matched four-arm search. One route proposal per iteration, including invalid proposals."""
from pathlib import Path
import sys, json, random, time, itertools
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'drt_energy_20261202'))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine,service,audit_routes
base=here.parent/'drt_energy_20261202/formal'
protocol=read(base/'protocol.json')
assert digest(DEFAULT_POOL)==protocol['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
torch.set_num_threads(1)
budget=16000
def run(scene,s,ref,cargo,add,reorder):
 e=RoadRouteEngine(s,protocol['config'],protocol['profile'],vehicles=9)
 ids=list(range(50));original=service(e,ref,ids)
 rng=random.Random(20261211+scene)
 refkm=sum(e.route(r)['distance'] for r in ref)
 best=(0,-refkm);winner=ref.copy();start=time.perf_counter()
 for step in range(budget):
  if step%4000==0:
   routes=ref.copy() if step==0 or step==8000 else winner.copy()
   free=set(cargo)-{v for r in routes for v in r}
  u=rng.random()
  if add and u<.16 and len(routes)<9 and len(free)>=4:
   k=len(routes);picks=rng.sample(sorted(free),4)
   picks.sort(key=lambda v:e.s['time_windows'][v-1][0]+rng.uniform(-.8,.8))
   cand=tuple(n for v in picks for n in (v,v+50))
  else:
   k=rng.randrange(len(routes));r=routes[k]
   if .16<=u<.36:
    a=rng.randrange(len(r));b=rng.randrange(len(r));t=list(r);t.insert(b,t.pop(a));cand=tuple(t)
   elif free:
    v=rng.choice(sorted(free));a,b=sorted(rng.sample(range(len(r)+2),2));t=list(r);t.insert(a,v);t.insert(b,v+50);cand=tuple(t)
   else:
    cand=r
  val=e.route(cand)
  if val is None:continue
  if not reorder and k<len(ref) and tuple(v for v in cand if e.s["node_type"][v-1]==1)!=ref[k]:continue
  if any(w-original[j][0]>5.006 for j,(w,ride) in service(e,[cand],ids).items()):continue
  if k==len(routes):routes.append(cand)
  else:
   old=routes[k]
   if len(old)==len(cand) and val['distance']>e.route(old)['distance']+1e-8:
    if u>=.18:continue
   routes[k]=cand
  free.difference_update(cand)
  score=(len(cargo)-len(free),-sum(e.route(t)['distance'] for t in routes))
  if score>best:best=score;winner=routes.copy()
 routes=winner
 assert e.cost(routes) and audit_routes(s,routes,protocol['config'],vehicles=9)['valid']
 for r,t in zip(ref,routes):
  seq=tuple(v for v in t if e.s['node_type'][v-1]==1)
  assert sorted(seq)==sorted(r) and (reorder or seq==r)
 assert add or len(routes)==len(ref)
 times=service(e,routes,ids);assert times.keys()==original.keys()
 delta=np.maximum(0,[[times[j][a]-original[j][a] for a in (0,1)] for j in sorted(original)])
 assert max(delta[:,0])<=5.006
 def metrics(rs):return [sum(v in cargo for r in rs for v in r),sum(e.route(r)['distance'] for r in rs)]
 return dict(scene=scene,add=add,reorder=reorder,ref=ref,routes=routes,cargo=cargo,old=metrics(routes[:len(ref)]),new=metrics(routes[len(ref):]),refkm=refkm,newtrips=len(routes)-len(ref),delta=delta.tolist(),pax=sorted(original),seconds=time.perf_counter()-start)
rows=[]
for scene in protocol['indices']:
 s=pool[scene];old=read(base/f'scene_{scene:03}.json')['pax'];ix=old['keep']
 ref=[tuple(ix[(n-1)%len(ix)]+1+50*(n>len(ix)) for n in r) for r in old['routes']]
 cargo=[i+1 for i in range(50) if s['node_type'][i]!=1]
 for a,b in itertools.product((0,1),repeat=2):rows.append(run(scene,s,ref,cargo,a,b))
 (here/'runs.json').write_text(json.dumps(rows))
