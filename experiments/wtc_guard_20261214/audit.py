import json,sys,gzip,collections,hashlib,statistics
from pathlib import Path
import numpy as np,pandas as pd
d=json.load(open('fixed.json'))
assert len(d)==128 and {x['scene'] for x in d}==set(range(128))
assert [x['scene'] for x in d if x['bad']]==[44,119]
for x in d:
 assert sorted(sum(x['ref'],[]))==sorted(sum(x['buffer'],[]))
 for r in x['buffer']:
  assert len(r)>=8
  assert all(i>50 or r.index(i)<r.index(i+50) for i in r)
data=[]
for f in sorted(Path('check').glob('*.gz')):
 for group in json.load(gzip.open(f)):
  g={x[0]['policy']:x for x in group}
  assert len(g)==7
  def truck(k):return set(z[1] for z in g[k][2])
  for k in ['J','G','T10','R','I','T20']:
   row,loss,c,_=g[k];q=g['P'][0]
   assert row['safe']==int(row['overtime']==q['overtime']==row['late_return']==q['late_return']==0)
   assert row['cargo']<=row['accepted']==len(truck(k))
   assert row['paxok']-q['paxok']==row['gain']-len(loss)
   assert truck(k) or not loss
   veh={z[2] for z in c}
   x=next(x for x in d if x['scene']==row['scene'])
   assert all(any(int(v) in x['buffer'][u] for u in veh) for v in loss)
  a,b=g['J'][0],g['T10'][0]
  data.append([a['scene'],a['rep'],a['loss'],b['loss'],a['both'],b['both'],bool(truck('J')) and truck('J')==truck('T10'),a['delays'],sum(v[1]>10.006 for v in g['J'][1].values()),a['gain'],a['safe']])
t=pd.DataFrame(data,columns='scene rep J T10 ja ta same delay late gain safe'.split())
assert len(t)==2820 and len(t.groupby('scene'))==94
print('same accepted set (nonempty)',t[t.same].sum().to_dict())
print('all',t.sum().to_dict())
print('same both volumes >0',t[(t.ja==t.ta)&(t.ta>0)].sum().to_dict())
r=t.groupby('scene').sum()
print('scenario changes',sum(r.J<r.T10),sum(r.J==r.T10),sum(r.J>r.T10))
delta=t.J-t.T10
loo=(delta.sum()-r.J+r.T10)/2790
print('LOO',loo.min(),loo.max())
print('threshold stats', (t.J>0).sum(),(t.T10>0).sum())
t.to_csv('posthoc.csv',index=False)
df=pd.read_csv('runs.csv.gz')
assert len(df)==48220
v=df[df['mode']=='check'].set_index(['policy','scene','rep']).sort_index()
for k in ['J','T10']:
 assert (v.loc[k].loss.to_numpy()==t[k].to_numpy()).all()
 print(k,v.loc[k][['pax','paxok','both','loss','gain','overtime','late10','delays','cargo']].sum().to_dict())
print('paired dev 10 matched shocks')
z=df[(df['mode']=='dev')&(df.rep<10)].groupby('policy')[['both','loss','money']].mean()
print(z.loc[['T10','J']])
for m in ['J','T10','R','G']:
 x=v.loc[m]
 print(m,'U100',100*x.loss.sum()/x.both.sum(),'unitp',[(8-(x.money-l*x.dh).sum()/x.cargo.sum()) for l in [0,10]],'safe',x.safe.sum(),'active',sum(x.safe*x.charged),'events',sum(x.safe*x.cases))
s=t.same.astype(float).to_numpy().reshape(94,30)
a=(t.J-t.T10).to_numpy().reshape(94,30)*s
rng=np.random.default_rng(261212)
I=rng.integers(94,size=(10000,94,1))
boot=[]
for i in range(0,10000,100):
 idx=I[i:i+100],rng.integers(30,size=(100,94,30))
 boot.extend(a[idx].sum((1,2))/s[idx].sum((1,2)))
print('same freight set',a.sum()/s.sum(),np.percentile(boot,[2.5,97.5]))
