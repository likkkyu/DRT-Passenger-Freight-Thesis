"""Paired cluster contrasts conditional on timescale estimates, using 32 x 30 shared draws."""
from pathlib import Path
import pandas as pd, numpy as np
out=Path(__file__).resolve().parent
z=pd.read_csv(out/'runs.csv').set_index(['case','plan','scene','rep']).sort_index()
assert z.index.is_unique and z.shape[0]==67200
assert (z.both<=z.cargo).all()
for k,s in z.groupby(level=[0,1]):
    assert s.trips.sum()==171*30 and s.pax.sum()==958*30
orig=pd.read_csv(out.parent/'ch6_20261211/paired.csv').query('cv==0.2').set_index(['scene','rep']).sort_index()
for lab,pre in [('P','ref'),('M0','mix')]:
    v=z.loc[('orig',lab)]
    assert v.index.equals(orig.index)
    for old,new in zip('freight km pickup ride overtime late_return late_freight'.split(),'cargo km pickup ride long late_return late_cargo'.split()):
        assert np.allclose(v[new],orig[pre+'_'+old])
rng=np.random.default_rng(261212)
ii=rng.integers(32,size=(10000,32,1));jj=rng.integers(30,size=(10000,32,30))
def boot(x):
    a=x.to_numpy().reshape(32,30)
    return a[ii,jj].sum((1,2))
den={key:boot(z.loc[('orig','P')][key]) for key in ['pax','trips']}
rows=[]
def compare(name,x,y,fields):
    d=z.loc[x][fields.split()]-z.loc[y][fields.split()]
    for k in fields.split():
        ds={'long':'trips','ride':'pax'}.get(k)
        mean=d[k].mean() if not ds else 100*d[k].sum()/z.loc[x][ds].sum()
        v=boot(d[k])/960 if not ds else 100*boot(d[k])/den[ds]
        rows.append([name,k,mean,*np.quantile(v,[.025,.975]),(d[k].groupby(level=0).mean()>1e-6).sum(),(d[k].groupby(level=0).mean() < -1e-6).sum()])
for a,b in [('M0','P'),('M5','M0'),('M10','M0'),('M10','P'),('M10','T20'),('M10','T5'),('T5','P')]:
    compare(a+'-'+b,('affine',a),('affine',b),'long ride both income')
for k in ['P','M0','M5','M10','T5']:
    compare(k+'_change',('affine',k),('orig',k),'long both income')
df=pd.DataFrame(rows,columns='pair field mean lo hi higher lower'.split())
df.to_csv(out/'paired.csv',index=False);print(df.round(4).to_string(index=False))
loo=[]
for tag,g in z.reset_index().groupby('case'):
    v=g.pivot(index=['scene','rep'],columns='plan',values='income').groupby(level=0).mean()
    for i in v.index:
        training=v.drop(index=i)
        k=training.mean().idxmax()
        loo.append([tag,i,k,v.loc[i,k]])
hold=pd.DataFrame(loo,columns=['case','scene','pick','value'])
hold.to_csv(out/'heldout.csv',index=False)
print(hold.groupby('case').value.agg(['mean',lambda v:(v< -1e-6).sum()]))
