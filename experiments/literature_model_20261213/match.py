"""Match freight by scenario, replication and request. Uses original records. No new solver runs."""
import torch,csv,json,gzip,hashlib,zipfile,io
from collections import Counter
from pathlib import Path
import pandas as pd,numpy as np
g=Path(__file__).resolve().parent
road=g.parent/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt'
zfile=next((g.parents[1]/'deliverables/学位论文_20261209').glob('六组动态调度*zip'))
for q in (road,zfile): print(q.name,hashlib.sha256(q.read_bytes()).hexdigest())
D=torch.load(road,weights_only=True,map_location='cpu')
if isinstance(D,dict):D=D['data']
Z=zipfile.ZipFile(zfile)
r=pd.read_csv(io.BytesIO(Z.read('experiments/dynamic_calibrated_20261212/runs.csv')))
r=r.loc[r.cv>0].copy()
r['name']=r.arm+np.where(r.reserve==10,'R','')
r=r.set_index(['scene','rep','name']).sort_index()
assert r.index.is_unique and len(r)==9600
matched={};seen=set();rel={};pax={};rows=[]
for name in sorted(Z.namelist()):
 if '/raw/' not in name or '_20_' not in name or not name.endswith('.json.gz'):continue
 for a in json.loads(gzip.decompress(Z.read(name))):
  i,j,k=a['i'],a['rep'],a['arm']+('R' if a['reserve'] else '')
  key=i,j,k
  assert key not in seen
  seen.add(key)
  d=D[i];w=d['time_windows'].double().numpy()*60-600
  ids=[v for v in range(1,51) if d['demand_cargo'][v-1]>0]
  svc={e['node']:e for e in a['log'] if e['event']=='service'}
  acc={e['order'] for e in a['log'] if e['event']=='accept'}
  assert set(svc)==acc|{v+50 for v in acc}
  releases={e['order']:e['time'] for e in a['log'] if e['event']=='release' and e['order'] in ids}
  assert set(releases)==set(ids) and releases==rel.setdefault(i,releases)
  assert acc-set(ids)==pax.setdefault(i,acc-set(ids))
  t=r.loc[key];deliver=ok=cnt=0
  for v in ids:
   status='N'
   if v in acc:
    cnt+=1
    x,y=svc[v],svc[v+50]
    if y['finish']>360.006:status='C'
    else:
     deliver+=1
     status='Y' if x['start']<=w[v-1,1]+.006 and y['arrival']<=w[v+49,1]+.006 else 'L'
     ok+=status=='Y'
   matched.setdefault((i,j,v),{})[k]=status
  assert (cnt,deliver,ok,len(ids),len(pax[i]))==(t.accepted,t.cargo,t.both,t.demand,t.pax),key
assert seen==set(r.index) and len(matched)==629*30 and sum(map(len,pax.values()))==958
s=pd.DataFrame.from_dict(matched,orient='index').sort_index();s.index.names=['scene','rep','id']
assert not s.isna().any().any() and s.shape==(18870,10)
assert (s[['A1','B1']]=='N').all().all()
s.to_csv(g/'order_status.csv.gz',compression={'method':'gzip','mtime':1})
for l,h in [('A2','A3'),('B2','B3'),('B2','B2R'),('B3','B3R'),('B2R','B3R')]:
 print(l,h);print(pd.crosstab(s[l],s[h]))
 for mark in ['YL','Y']:
  u,v=(s[t].isin(list(mark)) for t in (l,h))
  line=[l,h,mark,int((u&v).sum()),int((u&~v).sum()),int((~u&v).sum()),int(v.sum()-u.sum())]
  print(line);rows.append(line)
pd.DataFrame(rows,columns='base other state shared base_only other_only net'.split()).to_csv(g/'pairs.csv',index=False)
for k,t in r.groupby(level='name'):
 u=r.xs(k,level='name');ref=r.xs(k[0]+'1',level='name')
 cost=u.km-ref.km+13.4*(u.overtime-ref.overtime)
 print(k,int(t.cargo.sum()),int(t.both.sum()),'trip, pax %, full, timely',*(round(v,5) for v in [100*t.overtime.sum()/t.trip.sum(),100*t.paxok.sum()/t.pax.sum(),(8*u.cargo-cost).mean(),(8*u.both-cost).mean()]))
