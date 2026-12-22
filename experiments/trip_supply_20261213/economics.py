"""Paired change in net costs under the additional vehicle-hour rate from Appendix C."""
from pathlib import Path
import numpy as np,pandas as pd
g=Path(__file__).resolve().parent
q=np.random.default_rng(261212)
a=q.integers(32,size=(10000,32,1));b=q.integers(30,size=(10000,32,30))
W=np.ones((10001,960))
for j,ids in enumerate((30*a+b).reshape(10000,960),1):W[j]=np.bincount(ids,minlength=960)
out=[]
for folder in ('runs','flexible'):
 d=pd.read_csv(g/(folder+'.csv.gz')).set_index(['arm','supply','scene','rep']).sort_index()
 for arm in ('B1','B2','B3'):
  x=d.loc[arm,'full'];y=d.loc[arm,'less'];assert x.index.equals(y.index) and len(x)==960
  z=x-y
  base=z.km+13.4*z.overtime-8*z.cargo
  for price in [0,10]:
   spent=base+price*z.duration/60
   num=redacted@example.org_numpy();den=redacted@example.org_numpy();assert min(den)>0
   av=num/960;unit=num/den
   if price==0:
    fromfile=pd.read_csv(g/('intervals.csv' if folder=='runs' else 'flex_intervals.csv')).set_index(['comparison','metric'])
    for name,value in [('pay',av),('per_compliant',unit)]:
     old=fromfile.loc[('f'+arm[-1]+'-l'+arm[-1],name)]
     assert np.allclose([value[0],*np.percentile(value[1:],[2.5,97.5])],old.values,rtol=0,atol=1e-9)
   out.append([folder,arm,price,z.duration.mean(),av[0],*np.percentile(av[1:],[2.5,97.5]),unit[0],*np.percentile(unit[1:],[2.5,97.5]),(spent.groupby('scene').mean()<0).sum()])
df=pd.DataFrame(out,columns='model arm rate added_minutes cost low high unit unit_low unit_high negative_scenes'.split())
df.to_csv(g/'hours.csv',index=False);print(df.round(4).to_string(index=False))
