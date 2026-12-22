"""Independent replay and inference checks. Run after pipeline.py."""
from core import *
from collections import Counter
sys.path.insert(0,str(E/'audit_v2_20261126'))
from validated_audit import audit
from scipy.spatial.distance import cdist
import numpy as np
def physical(x,routes):
 xy=np.vstack((x['depot'].numpy(),x['loc'].numpy())).astype(float)
 travel=cdist(xy,xy)*24
 w=x['time_windows'].numpy().astype(float)*60
 pax={};late=set();distance=0.
 for route in routes:
  u=0;t=max(600,w[route[0]-1,0]-travel[0,route[0]])
  start={}
  for v in route:
   arr=t+travel[u,v];distance+=travel[u,v]/2.4
   t=max(arr,w[v-1,0])
   if v<=50:start[v]=t
   elif int(x['node_type'][v-1])==1:pax[v-50]=np.array([start[v-50],t-start[v-50]-3,t])
   elif arr>w[v-1,1]+.006:late.add(v-50)
   t+=3;u=v
  distance+=travel[u,0]/2.4
 return pax,late,distance
cfg=ac.audit_config(ac.parameters(Config),50,9)
counts=Counter()
def replay(x,r,name):
 a=r['actions']
 v=audit(x,a,cfg)
 assert not v['violations'] and not v['unfulfilled'] and r['err']<.02
 routes=split_actions(a,50)
 assert all(len(route)>=8 for route in routes) and len(routes)==r['vehicles']<=9
 p,l,d=physical(x,routes)
 assert abs(d-r['distance'])<1e-5 and len(p)==r['pax'] and r['cargo']+len(p)==50-a.count(101)==r['completed']
 counts[name]+=1
for rel,h in read(D/'lock.json').items():assert sha(E.parent/rel)==h
data={k:dataset(k) for k in read(D/'data/manifest.json')}
allids=[fp(x) for xs in data.values() for x in xs]
assert len(set(allids))==len(allids)==626
for arm in ('base_1234','base_4321','base_8765','high_1234','low_1234','new_1234'):
 for i in range(64):
  for j,r in enumerate(read(D/arm/f'b{i:02d}.json')['rows']):replay(data['train'][4*i+j],r,'train')
 weights=torch.load(D/arm/'step64.pt',map_location='cpu',weights_only=True)
 assert all(torch.isfinite(v).all() for v in weights.values())
for name,n in [('validation_raw',352),('test_work',512),('test_time',64)]:
 files=list((D/name).glob('*.json'))
 assert len(files)==n
 for file in files:
  x=data[name.split('_')[0]][int(file.name[:2])]
  r=read(file)
  replay(x,r['raw'],name)
  if name=='test_time':
   assert read(D/'test_work'/file.name)['raw']['actions']==r['raw']['actions']
   assert (r['seconds']>=3)==(r['final'] is None)
   if r['elapsed']>3 and r['final']:assert r['final']==r['raw']
  if name=='test_work':assert r['iterations']==5 and r['final']['objective']<=r['raw']['objective']+1e-6
  if r.get('final'):replay(x,r['final'],name+'_final')
for i,x in enumerate(data['test']):
 batch=read(D/'bridge'/f'{i:02d}.json')
 for label,r in batch.items():
  orig,shared,extra=r['original'],r['shared'],r['extra']
  assert orig==batch['deadline_5']['original'] and len(orig)==len(shared)==r['trips']
  assert len(extra)==r['added'] and len(extra)+len(shared)<=9
  replay(x,r['total'],'bridge')
  assert [list(v) for v in split_actions(r['total']['actions'],50)]==shared+extra
  ids={j+1 for j,t in enumerate(x['node_type'][:50]) if t==1}
  assert all([v for v in s if (v-1)%50+1 in ids]==o for o,s in zip(orig,shared))
  base,_,d=physical(x,orig)
  cur,late,km=physical(x,shared)
  ex,late_ex,kmex=physical(x,extra)
  assert not ex and not late and base.keys()==cur.keys()
  assert abs(km-d-r['increment_km'])<1e-5 and abs(kmex-r['extra_km'])<1e-5
  changes=[cur[j]-base[j] for j in cur]
  assert sum(t[0]<-.006 or max(t)>5.006 for t in changes)==r['breach']
  if label.endswith('_5'):assert r['breach']==0
  assert len(ids)-len(cur)==r['unplanned'] and len(cur)==r['accepted']
  assert sum(map(len,shared))//2-len(cur)==r['cargo_shared']
  assert sum(map(len,extra))//2-len(late_ex)==r['extra_ontime']
print('PASS',counts)
