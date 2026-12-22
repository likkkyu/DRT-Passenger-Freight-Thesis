import json, pandas as pd,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parent
from pilot import *
pool=torch.load(D/'sample.pt',map_location='cpu',weights_only=True)['data']
rows=[]
for i,s in enumerate(pool,288):
 a=c.read(D/f'random_plans/{i}.json')
 b=c.read(D/f'plans/{i}.json')
 for k,x in a.items():
  for tag,p in [('random',x),('trained',b[k])]:
   n=p['passengers'];m=p['after']['completed']
   for field,ct in [('raw',p['initial']['completed']),('ref',m)]:
    au=audit_routes(s,p[field],c.p['config'],vehicles=9)
    assert au['valid'] and au['completed']==ct and p['steps']==50
   rows.append(dict(scene=i,key=k,arm=tag,init=100*p['initial']['completed']/n,post=100*m/n,confirm=0 if p['bad'] else 100*m/n,fail=int(p['bad']>0),obj=p['after']['objective']))
r=pd.DataFrame(rows);assert len(r)==384
r.to_csv(D/'extra.csv',index=False)
print(r.groupby('arm').mean(numeric_only=True));print(r.groupby('arm').fail.sum())
v=r.groupby(['arm','scene']).mean(numeric_only=True)
idx=np.random.default_rng(26121807).integers(0,64,(20000,64))
for m in ['init','post','confirm','obj']:
 x=(v.loc['trained'][m]-v.loc['random'][m]).values
 print(m,x.mean(),np.quantile(x[idx].mean(1),[.025,.975]))
