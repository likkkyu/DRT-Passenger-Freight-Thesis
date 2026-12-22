"""Independently check held-out factors, paired arithmetic and saved simulations."""
import csv,hashlib,math,sys,statistics
import numpy as np,pandas as pd
from pathlib import Path
g=Path(__file__).resolve().parent
a=pd.read_csv(sys.argv[1]).to_numpy()
assert a.shape==(2976,156)
med=statistics.median
p=pd.read_csv(g/'window.csv').set_index(['first','day','slot'])
idx=[k for k in range(156) if sum(a[d*96+t,k]>0 for d in range(21) for t in range(40,64))>=.90*504]
assert len(idx)==93
for start in (1,11):
 for slot in range(48):
  arr=a[40+slot::96,:]
  base={k:med(v for v in arr[start-1:21,k] if v>0) for k in idx}
  for j in range(21,31):
   m=med(base[k]/arr[j,k] for k in idx if arr[j,k]>0)
   assert abs(m-p.loc[start,j+1,slot].factor)<1e-10
print('960 external factors verified from public data by direct indexing')
q=a.reshape(31,96,156)[:,40:64,idx]
r=np.nanmedian(np.where(q>0,q,np.nan)[:10],axis=(0,1));s=np.nanmedian(np.where(q>0,q,np.nan)[10:21],axis=(0,1))
print('Roads with lower positive median, blocks 11–21 vs 1–10',sum(s<r),'of',len(idx),'median ratio',med(s/r))
v=pd.read_csv(g/'runs.csv.gz');assert len(v)==28800
out=pd.read_csv(g/'summary.csv').set_index(['mode','arm','reserve'])
dates=pd.read_csv(g/'days.csv').set_index(['mode','arm','reserve','day'])
for keys in [['mode','arm','reserve'],['mode','arm','reserve','day']]:
 for k,h in v.groupby(keys):
  base=(k[0],k[1][0]+'1',0,*k[3:])
  first=out if len(keys)==3 else dates
  def get(x):
   w=v[(v['mode']==x[0])&(v.arm==x[1])&(v.reserve==x[2])]
   if len(x)==4:w=w[w.day==x[3]]
   return w
  b=get(base)
  assert len(h)==len(b)==(960 if len(keys)==3 else 96)
  assert sum(h.pax)==sum(b.pax) and sum(h.trip)==sum(b.trip)
  assert set(zip(h.scene,h.rep))==set(zip(b.scene,b.rep))
  cost=sum(h.km)-sum(b.km)+13.4*(sum(h.overtime)-sum(b.overtime))
  assert np.allclose(first.loc[k,['over','ok','both','full','timely']],[100*sum(h.overtime)/sum(h.trip),100*sum(h.paxok)/sum(h.pax),sum(h.both)/len(h),(8*sum(h.cargo)-cost)/len(h),(8*sum(h.both)-cost)/len(h)],rtol=0,atol=1e-8)
print('All 30 full and 300 day-specific strata matched.')
c=pd.read_csv(g/'cost.csv')
orig=pd.read_csv(g.parent/'degree_review_20261212/levels.csv').set_index(['arm','reserve'])
raw=pd.read_csv(g.parent/'degree_review_20261212/time_cost.csv').set_index(['arm','r'])
for z in c.itertuples():
 i=(z.arm,z.reserve)
 total=z.perkm*raw.loc[i,'km']+z.perhour*raw.loc[i,'duration']/60+z.pertrip*(orig.loc[i,'overtime']-orig.loc[('B1',0),'overtime'])
 assert abs(z.threshold*z.quantity-total)<1e-8 and abs(z.net8-(8*z.quantity-total))<1e-8
print('Verified',len(c),'tariff combinations including both settlement rules')
