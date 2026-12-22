"""Based on ch4_20261210/run_ch4.py. Separate output, unchanged insertions, four joint protections."""
from pathlib import Path
import sys,random,json
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'drt_energy_20261202'))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine,service,audit_routes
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
 assert set(original)==set(map(int,old['passengers']))
 cargo=[j+1 for j in range(50) if e.s['node_type'][j]!=1]
 random.Random(261210+i).shuffle(cargo)
 def run(b,h,fraction,cap):
  routes=ref.copy()
  offered=sorted(cargo[:round(len(cargo)*fraction)],key=lambda x:(e.s['time_windows'][x-1][1],x))
  count=[0]*5
  for x in offered:
   best=None
   for k,r in enumerate(routes):
    for a in range(len(r)+1):
     for z in range(a+1,len(r)+2):
      t=r[:a]+(x,)+r[a:z-1]+(x+50,)+r[z-1:]
      count[0]+=1
      val=e.route(t)
      if val is None:continue
      count[1]+=1
      if max(np.cumsum([e.s['demand_cargo'][v-1]*20 for v in t]))>cap+.001:continue
      count[2]+=1
      times=service(e,[t],list(range(50)))
      if any(w-original[j][0]>b+.006 for j,(w,u) in times.items()):continue
      count[3]+=1
      if any(u-original[j][1]>h+.006 for j,(w,u) in times.items()):continue
      count[4]+=1
      trial=(val['energy']-e.route(r)['energy'],k,t)
      if best is None or trial<best:best=trial
   if best:routes[best[1]]=best[2]
  c=e.cost(routes);o=e.cost(ref)
  assert audit_routes(s,routes,p['config'],vehicles=9)['valid']
  ts=service(e,routes,list(range(50)))
  assert set(ts)==set(original)
  delta=[[max(0,w-original[j][0]),max(0,u-original[j][1])] for j,(w,u) in ts.items()]
  assert max(a for a,z in delta)<=b+.006 and max(z for a,z in delta)<=h+.006
  rows.append(dict(scene=i,b=b,h=h,f=fraction,cap=cap,offered=len(offered),pax=len(ts),trips=len(ref),cargo=c['completed']-len(ts),km=c['distance']-o['distance'],energy=c['energy']-o['energy'],delay=np.mean(delta,axis=0).tolist(),p90=np.percentile(delta,90,axis=0).tolist(),counts=count,routes=routes,passenger_routes=ref,orders=offered))
 for b,h in [(0,999),(3,999),(5,999),(10,999),(999,0),(999,5),(999,10),(999,15),(0,0),(0,5),(5,0),(5,5)]:
  run(b,h,1,20)
 print('scene',i,'rows',len(rows),flush=True)
archive=read(here.parent/'ch4_20261210/results.json')
expected={(z['scene'],z['b'],z['h']):z for z in archive if z['f']==1 and z['cap']==20}
assert len(expected)==256
for z in rows:
 k=z['scene'],z['b'],z['h']
 if k in expected:assert json.loads(json.dumps(z))==expected[k],k
assert len(rows)==384
print('All 256 single-factor results exactly reproduced, including routes, delays and counts.')
(here/'joint.json').write_text(json.dumps(rows,allow_nan=False))
