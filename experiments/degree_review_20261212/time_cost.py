from pathlib import Path
import pandas as pd,numpy as np
f=Path(__file__).resolve().parent
base=pd.read_csv(f.parent/'dynamic_calibrated_20261212/runs.csv').query("cv==0.2")
df=pd.concat([base]+[pd.read_csv(k) for k in sorted((f/'rows').glob('*.csv'))]).query("arm in ['B1','B2','B3']").sort_values(['scene','rep'])
g=df.query("arm=='B1'").set_index(['scene','rep'])
assert len(g)==960 and g.index.is_unique
rng=np.random.default_rng(261212)
i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
W=np.vstack([np.bincount(u,minlength=960) for u in (i*30+j).reshape(10000,960)])/960.
rows=[]
for (a,r),b in df.groupby(['arm','reserve']):
 t=b.set_index(['scene','rep']); assert t.index.equals(g.index)
 k=t.km-g.km;dt=t.duration-g.duration;o=t.overtime-g.overtime
 cash=8*t.cargo-k-13.4*o;paid=8*t.both-k-13.4*o
 assert np.allclose([cash.mean(),paid.mean()],pd.read_csv(f/'levels.csv').query('arm==@a and reserve==@r')[['full','timely']].values[0])
 z=dict(arm=a,r=r,km=k.mean(),duration=dt.mean(),early=100*t.early.sum()/t.pax.sum(),late=100*t.own5.sum()/t.pax.sum(),outside=100*(t.early+t.own5).sum()/t.pax.sum(),full=cash.mean(),timely=paid.mean())
 for name,series in [('duration',dt),('full10',cash-10*dt/60),('paid10',paid-10*dt/60),('full20',cash-20*dt/60),('paid20',paid-20*dt/60)]:
  z[name]=series.mean()
  z[name+'lo'],z[name+'hi']=np.percentile(redacted@example.org,[2.5,97.5])
 for n,s in [('full',cash),('paid',paid)]:
  if dt.mean()>0 and s.mean()>0:z[n+'_balance']=60*s.mean()/dt.mean()
 rows.append(z)
out=pd.DataFrame(rows);out.to_csv(f/'time_cost.csv',index=False)
print(out.query('r in [0,10,20]').round(4).to_string(index=False))
d=pd.read_csv(f/'decision.csv')
print(pd.crosstab(d['drop']>.5,np.sign(d.cash)))
