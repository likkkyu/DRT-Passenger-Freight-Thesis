from pathlib import Path
import sys,pandas as pd,json, numpy as np
f=Path(__file__).resolve().parent
src=f.parent/'ch4_factorial_20261211'
# run_factorial executes its entire experiment on import. Read the frozen inputs directly.
energy=f.parent/'drt_energy_20261202';sys.path.insert(0,str(energy))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine
protocol=read(energy/'formal/protocol.json')
assert digest(DEFAULT_POOL)==protocol['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
torch.set_num_threads(1)
rows=[]
for x in json.load(open(src/'runs.json')):
 e=RoadRouteEngine(pool[x['scene']],protocol['config'],protocol['profile'],vehicles=9)
 cargo=set(x['cargo']);old=len(x['ref']);shared=set();done=set();fixed=set();realkm=mixed=allkm=0.;mt=0
 for j,r in enumerate(x['routes']):
  p=set();g=set();km=0.
  for u,v in zip([0]+r,r+[0]):
   if u:
    b=(u-1)%50+1;bag=g if b in cargo else p
    if u<=50:
     bag.add(b)
     if b in cargo:
      assert b not in done;done.add(b)
      if j<old:fixed.add(b)
    else:bag.remove(b)
   length=e.distance[u][v];km+=length
   if g and p and length>0:
    assert j<old
    shared.update(g);mixed+=length;mt+=60*e.travel[u][v]
  assert not g and not p
  if j<old:realkm+=km
  allkm+=km
 assert abs(realkm-x['old'][1])<1e-5 and abs(allkm-realkm-x['new'][1])<1e-5
 assert len(fixed)==x['old'][0] and len(done)==len(fixed)+x['new'][0] and shared<=fixed
 rows.append(dict(scene=x['scene'],add=x['add'],reorder=x['reorder'],total=len(done),existing=len(fixed),same=len(shared),serial=len(fixed-shared),oldkm=realkm,mixed=mixed,minutes=mt))
a=pd.DataFrame(rows);assert len(a)==128
a.to_csv(f/'overlap.csv',index=False)
s=a.groupby(['add','reorder']).sum();s['ratio']=s.mixed/s.oldkm*100
print(s.round(4).to_string())
t=pd.read_csv(f.parent/'verification_20261212/transitions.csv');assert len(t)==800 and not t.duplicated(['scene','order']).any()
ll=[]
for u,v in [('locked','insertion'),('insertion','resequence')]:
 for typ,g in t.groupby('passenger'):
  d1=g[u]!='unserved';d2=g[v]!='unserved'
  ll.append([u,v,typ,len(g),sum(d1),sum(~d1&d2),sum(d1&~d2),sum(d2),int(d2.sum()-d1.sum())])
comp=pd.DataFrame(ll,columns='from to pax count before gained lost after net'.split());print(comp.to_string(index=False));comp.to_csv(f/'flows.csv',index=False)
st=pd.read_csv(f.parent/'ch5_stability_20261211/runs.csv')
assert len(st)==640 and not st.duplicated(['scene','repeat','arm']).any()
for c in ['total','cargo','pax']:
 y=st.pivot(index=['scene','repeat'],columns='arm',values=c)
 b=y['D2-SP-5']-y['D1-SP-5'];print(c,b.groupby('repeat').sum().tolist(),b.mean())
