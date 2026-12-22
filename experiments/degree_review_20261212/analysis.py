from pathlib import Path
import numpy as np,pandas as pd
f=Path(__file__).resolve().parent
t=pd.read_csv(f.parent/'dynamic_calibrated_20261212/runs.csv').query('cv==0.2')
z=pd.concat([pd.read_csv(p) for p in sorted((f/'rows').glob('*.csv'))])
assert len(z)==11520 and set(z.reserve)=={5,15,20}
df=pd.concat([t,z]).sort_values(['scene','rep','arm','reserve'])
assert len(df)==21120 and not df.duplicated(['scene','rep','arm','reserve']).any()
df['plan']=df.arm.str[0]; idx=['scene','rep','plan']
base=df[df.arm.str[1]=='1'].set_index(idx)
df=df.join(base[['km','overtime','duration','pax','trip','demand']],on=idx,rsuffix='_0',validate='many_to_one')
assert all(df[k].equals(df[k+'_0']) for k in ['pax','trip','demand'])
df['cost']=df.km-df.km_0+13.4*(df.overtime-df.overtime_0)
df['full']=8*df.cargo-df.cost;df['timely']=8*df.both-df.cost
rng=np.random.default_rng(261212)
i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
W=np.vstack([np.ones(960)]+[np.bincount(u,minlength=960) for u in (i*30+j).reshape(10000,960)])
cols='both cargo full timely cost pax trip overtime own5 paxok either'.split()
m={};res=[]
for (a,r),g in df.groupby(['arm','reserve']):
 assert len(g)==960 and g.trip.sum()==5130 and g.pax.sum()==28740 and g.demand.sum()==18870
 assert list(zip(g.scene,g.rep))==[(x,j) for x in sorted(df.scene.unique()) for j in range(30)]
 y=pd.DataFrame(W@g[cols].values/960,columns=cols)
 y['over']=100*y.overtime/y.trip;y['ok']=100*y.paxok/y.pax;y['delay']=100*y.own5/y.pax
 y['break_full']=y.cost/y.cargo.replace(0,np.nan);y['break_timely']=y.cost/y.both.replace(0,np.nan)
 m[a,r]=y
 res.append(dict(arm=a,reserve=r,**y.iloc[0].to_dict()))
summ=pd.DataFrame(res);summ.to_csv(f/'levels.csv',index=False)
print(summ[['arm','reserve','both','over','ok','delay','full','timely','break_full','break_timely']].round(4).to_string(index=False))
lines=[]
for (a,r),y in m.items():
 if a[1]=='1':continue
 for ref in sorted(set([(a[0]+'1',0),(a,0),(a,10),(a,max(0,r-5))])):
  if (a,r)==ref:continue
  p=y-m[ref]
  for k in ['both','full','timely','over','ok','delay']:
   lo,hi=np.percentile(p[k].values[1:],[2.5,97.5])
   lines.append(dict(arm=a,r=r,base=ref[0],base_r=ref[1],metric=k,value=p[k][0],lo=lo,hi=hi))
g=pd.DataFrame(lines);g.to_csv(f/'paired.csv',index=False)
print(g.query("arm=='B2' and r>=10 and (base=='B1' or base_r==10 or base_r==15)").round(5).to_string(index=False))
pres=pd.concat([pd.read_csv(p) for p in sorted((f/'clocks').glob('*.csv'))])
assert len(pres)==15360 and not pres.duplicated(['scene','rep','arm','reserve','stream']).any()
for a,b in pres.groupby('arm'):
 assert a in ['B2','B3'] and set(b.reserve)=={10,20}
cl=pd.concat([df[df.arm.isin(['B2','B3']) & df.reserve.isin([10,20])][pres.columns.drop('stream')].assign(stream=0),pres])
cl=cl.join(base.xs('B',level='plan')[['km','overtime','pax','trip','demand']],on=['scene','rep'],rsuffix='_0',validate='many_to_one')
assert all(cl[k].equals(cl[k+'_0']) for k in ['pax','trip','demand'])
cl['cost']=cl.km-cl.km_0+13.4*(cl.overtime-cl.overtime_0)
cl['full']=8*cl.cargo-cl.cost;cl['timely']=8*cl.both-cl.cost
cr=cl.groupby(['arm','reserve','stream'])[['both','full','timely','overtime','paxok','trip','pax']].mean()
cr['ok']=100*cr.paxok/cr.pax;cr['over']=100*cr.overtime/cr.trip
cr.to_csv(f/'release.csv');print(cr[['both','full','timely','ok','over']].round(4).to_string())
# Refit choice on remaining scenes, taking passenger ratios over the aggregate denominator.
opt=df[df.plan=='B'].groupby(['scene','arm','reserve'])[['pax','trip','overtime','paxok','both','full','timely']].sum()
total=opt.groupby(['arm','reserve']).sum();ret=[]
for i in sorted(df.scene.unique()):
 tr=total-opt.loc[i];test=opt.loc[i]
 for p in ['full','timely']:
  for delta in [0,0.5,1.0]:
   ok=100*tr.paxok/tr.pax
   trad=tr.loc[ok>=ok.loc[('B1',0)]-delta-1e-10]
   label=trad[p].idxmax()
   ret.append(dict(scene=i,criterion=p,delta=delta,arm=label[0],reserve=label[1],**test.loc[label].to_dict()))
ret=pd.DataFrame(ret);ret.to_csv(f/'heldout.csv',index=False)
for (target,delta),u in ret.groupby(['criterion','delta']):
 print(target,delta,u.groupby(['arm','reserve']).size().to_dict(),'cash',u[target].sum()/960,'ok',100*u.paxok.sum()/u.pax.sum(),'over',100*u.overtime.sum()/u.trip.sum(),'both',u.both.sum()/960,'nonneg',sum(u[target]>0),sum(u[target]<0))
pure=base.xs('B',level='plan').groupby(level='scene')[['paxok','pax']].sum()
combined=[]
for (price,d),u in ret.groupby(['criterion','delta']):
 k=u.set_index('scene');delta=100*(pure.paxok-k.paxok)/pure.pax
 combined.append(dict(rule=price,tol=d,paid=k[price].sum()/960,qty=k.both.sum()/960,passok=100*k.paxok.sum()/k.pax.sum(),violations=(delta>d+1e-9).sum(),worst=delta.max(),positive=(k[price]>0).sum(),zero=(k[price]==0).sum(),negative=(k[price]<0).sum()))
pd.DataFrame(combined).to_csv(f/'folds.csv',index=False)
