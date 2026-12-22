from pathlib import Path
import sys, json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'model_audit_20261212'))
from audit_static import arrays,calibrated,load,road
import numpy as np
samples=load(road)+load(D/'new.pt')
assert len(samples)==224 and len({tuple(z['road_node_ids'].tolist()) for z in samples})==224
valid=trips=pax=unused=freight=0
for r in json.load(open('fixed.json')):
 i=r['scene']
 km,h,w,p,f=arrays(samples[i]);m=calibrated(km)
 routes=r['buffer'];S=set();bad=0
 for route in routes:
  assert len(route)>=8
  live={};last=0;t=dep=max(0,w[route[0],0]-m[0,route[0]])
  for v in route:
   assert p[v] and not f[v]
   t=max(t+m[last,v],w[v,0]);last=v
   if v<=50:
    assert v not in S
    S.add(v);live[v]=t+3
    bad+=max(0,t-w[v,1]-.006)+5*max(0,len(live)-6)
   else:
    bad+=max(0,t-live.pop(v-50)-min(70,h[v-50,v]+30)-.006)
   t+=3
   bad+=5*max(0,round(sum(p[u] for u in live))-15)
  assert not live
  bad+=max(0,t+m[last,0]-min(360,dep+180)-.006)
 assert np.isclose(r['bad'],bad,rtol=1e-5,atol=1.e-6),(i,bad,r['bad'])
 assert {i for i in range(1,51) if f[i]}==set(r['cargo'])
 if r['bad']:print('excluded',i,r['bad']);continue
 valid+=1;trips+=len(routes);pax+=len(S);unused+=50-len(r['cargo'])-len(S);freight+=len(r['cargo'])
print('valid trips pax unconfirmed freight',valid,trips,pax,unused,freight)
