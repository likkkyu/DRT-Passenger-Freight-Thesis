from pathlib import Path
import pandas as pd,numpy as np,zipfile,hashlib
f=Path(__file__).resolve().parent
e=f.parent/'dynamic_calibrated_20261212'
old=pd.read_csv(e/'runs.csv').query('cv==0.2')
extra=pd.concat([pd.read_csv(p) for p in sorted((f/'rows').glob('*.csv'))])
other=pd.concat([pd.read_csv(p) for p in sorted((f/'clocks').glob('*.csv'))])
assert len(extra)==11520 and len(other)==15360 and len(old)==9600
df=pd.concat([old.assign(stream=0),extra.assign(stream=0),other])
assert not df.duplicated(['arm','reserve','scene','rep','stream']).any()
assert df.cv.eq(.2).all() and df.both.le(df.cargo).all() and df.cargo.le(df.accepted).all()
levels=pd.read_csv(f/'levels.csv').set_index(['arm','reserve'])
rel=pd.read_csv(f/'release.csv').set_index(['arm','reserve','stream'])
for (a,r,s),g in df.groupby(['arm','reserve','stream']):
 assert len(g)==960 and set(g.rep)==set(range(30)) and g.scene.nunique()==32
 m=g.set_index(['scene','rep']).sort_index()
 b=old[old.arm==a[0]+'1'].set_index(['scene','rep']).sort_index()
 assert m[['pax','trip','demand']].equals(b[['pax','trip','demand']])
 assert (m.pax.sum(),m.trip.sum(),m.demand.sum())==(28740,5130,18870)
 c=(m.km.sum()-b.km.sum()+13.4*(m.overtime.sum()-b.overtime.sum()))/960
 u=levels.loc[(a,r)] if s==0 else rel.loc[(a,r,s)]
 assert np.allclose([m.both.mean(),m.cargo.mean()*8-c,m.both.mean()*8-c,100*m.overtime.sum()/5130,100*m.paxok.sum()/28740],u[['both','full','timely','over','ok']])
print('All 38 cells of 960 runs verified, 26880 new and 9600 reused; traffic, demand, overrun rates, freight, passenger performance and both balances.')
h=pd.read_csv(f/'heldout.csv')
assert len(h)==192
s=df.query("stream==0 and arm in ['B1','B2','B3']").copy()
s['gross']=s.km+13.4*s.overtime
for name,unit in [('full','cargo'),('timely','both')]:
 s[name]=s[unit]*8-s.gross
for x in h.itertuples():
 t=s[s.scene!=x.scene].groupby(['arm','reserve'])[['paxok','pax',x.criterion]].sum()
 assert len(t)==11 and t.pax.nunique()==1
 good=t[t.paxok>=t.loc[('B1',0),'paxok']-x.delta*t.pax/100-1e-7]
 assert good[x.criterion].idxmax()==(x.arm,x.reserve)
 b=s[s.scene==x.scene]
 gain=b[(b.arm==x.arm)&(b.reserve==x.reserve)][x.criterion].sum()-b[b.arm=='B1'][x.criterion].sum()
 assert np.isclose(gain,getattr(x,x.criterion))
print('192/192 out-of-fold choices and balances independently confirmed')
