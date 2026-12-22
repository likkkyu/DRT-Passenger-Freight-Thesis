"""Static insertions. Time unit hours, departures optional locked to reference, no later return optional."""
from pathlib import Path
import sys,json
from functools import lru_cache
h=Path(__file__).resolve().parent
sys.path.insert(0,str(h.parent/'drt_energy_20261202'))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine
torch.set_num_threads(1)
p=read(h.parent/'drt_energy_20261202/formal/protocol.json')
assert digest(DEFAULT_POOL)==p['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
cases=read(h/'joint.json')
output=[]
for src in cases:
 if src['b']!=src['h']:continue
 i=src['scene'];lim=src['b']
 e=RoadRouteEngine(pool[i],p['config'],p['profile'],vehicles=9)
 s=e.s;c=e.c;travel=e.travel;distance=e.distance;w=s['time_windows']
 ref=[tuple(q) for q in src['passenger_routes']]
 def start(q):return max(10,w[q[0]-1][0]-travel[0][q[0]])
 @lru_cache(50000)
 def calc(q,dep):
  t=dep;u=0;lp=lc=energy=0.;opened={};pax={}
  for v in q:
   j=v-1
   a=max(t+travel[u][v],w[j][0]);t=a+.05
   energy+=distance[u][v]*.18*(1+(lp*15*65+lc*20)/10000)
   if v<=50:
    if a>w[j][1]+.0001:return
    opened[v]=a
   else:
    pt=opened.pop(v-50)
    if s['node_type'][j]==1:
     r=a-(pt+.05)
     if r>70/60+.0001 or r-travel[v-50][v]>.5001:return
     pax[v-50]=(pt,r)
   lp+=s['demand_passenger'][j];lc+=s['demand_cargo'][j]
   if lp>1.0001 or lc>1.0001 or len(opened)>6:return
   u=v
  assert not opened
  end=t+travel[u][0]
  if end>min(dep+3,16)+.0001:return
  energy+=distance[u][0]*.18*(1+(lp*15*65+lc*20)/10000)
  return energy,pax,end
 for mode in ('free','start','both'):
  routes=ref.copy()
  def dep(k,q):return start(q if mode=='free' else ref[k])
  bases=[calc(q,start(q)) for q in ref]
  for x in src['orders']:
   best=None
   for k,q in enumerate(routes):
    base=bases[k]
    for a in range(len(q)+1):
     for b in range(a,len(q)+1):
      t=q[:a]+(x,)+q[a:b]+(x+50,)+q[b:]
      val=calc(t,dep(k,t))
      if not val or (mode=='both' and val[2]>base[2]+.0001):continue
      if any(max(u-base[1][j][0],v-base[1][j][1])>(lim+.006)/60 for j,(u,v) in val[1].items()):continue
      cand=(val[0]-calc(q,dep(k,q))[0],k,t)
      if best is None or cand<best:best=cand
   if best:routes[best[1]]=best[2]
  if mode=='free':assert routes==list(map(tuple,src['routes'])),(i,lim)
  output.append(dict(scene=i,lim=lim,mode=mode,routes=routes,departure=[dep(k,q) for k,q in enumerate(routes)],returned=[calc(q,dep(k,q))[2] for k,q in enumerate(routes)]))
print('Matched all 64 joint reference solutions. Total',len(output))
(h/'shift.json').write_text(json.dumps(output))
