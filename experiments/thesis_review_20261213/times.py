import sys,json,pandas as pd,numpy as np
from pathlib import Path
g=Path(__file__).resolve().parent
sys.path.insert(0,str(g.parent/'model_audit_20261212'))
from audit_static import arrays,load,road
data=load(road)
refs={x['scene']:x for x in json.loads((g/'joint.json').read_text())}
rows=[];names={};station=[];window=[]
for x in json.loads((g/'shift.json').read_text()):
 i=x['scene'];lim=x['lim'];mode=x['mode']
 km,tm,w,p,f=arrays(data[i]);ref=refs[i]['passenger_routes']
 def audit(q,d):
  assert len(q)>=8 and len(q)==len(set(q))
  t=d;u=0;live={};pax={};goods=set();over=set();wait=dist=0.
  for j,v in enumerate(q):
   if km[u,v]>0 and any(p[m] for m in live):over.update(m for m in live if f[m])
   dist+=km[u,v];t+=tm[u,v];a=max(t,w[v,0]);wait+=a-t
   if v<=50:
    assert a<=w[v,1]+.006001
    live[v]=a
    if f[v]:goods.add(v)
   else:
    z=live.pop(v-50)
    if f[v]:window.append([i,lim,mode,k,v-50,z,w[v-50,1],t,w[v,1],a+3,int(z<=w[v-50,1]+.006 and t<=w[v,1]+.006 and a+3<=360.006)])
    if p[v]:
     pax[v-50]=(z,a-z-3)
     assert a-z-3<=min(70,tm[v-50,v]+30)+.006001
   assert len(live)<=6 and sum(p[m] for m in live)<=15 and sum(f[m] for m in live)<=20
   u=v;t=a+3
  assert not live
  t+=tm[u,0];dist+=km[u,0]
  assert t<=min(d+180,360)+.006001
  return t,pax,goods,over,wait,dist
 assert len(ref)==len(x['routes'])==len(x['departure'])==len(x['returned'])
 goods=set();over=set();ds=[];delta=[];n=0;late=0
 for k,(s,q) in enumerate(zip(ref,x['routes'])):
  assert s==[v for v in q if p[v]]
  depart=lambda q:max(0,w[q[0],0]-tm[0,q[0]])
  d0=depart(s);d1=depart(q) if mode=='free' else d0
  t0,a,*_,w0,l0=audit(s,d0)
  t1,b,items,share,w1,l1=audit(q,d1)
  assert abs(d1-60*(x['departure'][k]-10))<1e-6 and abs(t1-60*(x['returned'][k]-10))<1e-6
  if mode=='both':assert t1<=t0+.006001
  assert not items & goods and items<=set(refs[i]['orders'])
  assert a.keys()==b.keys()
  ds.extend([[b[m][0]-a[m][0],b[m][1]-a[m][1]] for m in a])
  goods.update(items);over.update(share)
  delta.append([d1-d0,t1-t0,w1-w0,l1-l0])
  assert abs((t1-d1)-(t0-d0)-(w1-w0)-6*len(items)-(l1-l0)*2.4)<1.e-5
  station.append([i,lim,mode,k,d0,d1,t0,t1,w0,w1,l0,l1,len(items),len(share)])
 v=np.array(ds);z=np.array(delta)
 assert v.max()<=lim+.006001 and len(ds)==refs[i]['pax']
 names[i,lim,mode]=goods
 rows.append([i,lim,mode,len(goods),len(over),len(ds),len(delta),sum(z[:,0]<-.006),sum(z[:,1]>.006),min(z[:,0]),max(z[:,1]),*z.sum(0),*np.abs(v).max(0),*(v>.006).sum(0)])
y=pd.DataFrame(rows,columns='scene lim mode cargo overlap pax trips early late minD maxT dD dT dW dKM absB absH latepick longer'.split())
assert len(y)==192 and not y.duplicated(['scene','lim','mode']).any()
y.to_csv(g/'tally.csv',index=False)
ss=pd.DataFrame(station,columns='scene lim mode trip dep0 dep1 ret0 ret1 wait0 wait1 km0 km1 goods overlap'.split())
ss.to_csv(g/'trips.csv',index=False)
assert len(ss)==1026
summary=y.groupby(['lim','mode']).agg({k:'max' if k in ('maxT','absB','absH') else 'min' if k=='minD' else 'sum' for k in y.columns[3:]})
print(summary.round(5).to_string())
print('scenes positive',y[y.cargo>0].groupby(['lim','mode']).size())
print('with deliveries, unchanged bounds',ss[(ss.goods>0)&(ss.dep0==ss.dep1)&(ss.ret1<=ss.ret0+.006)].groupby(['lim','mode']).goods.sum())
win=pd.DataFrame(window,columns='scene lim mode trip order pickup limit1 arrival limit2 finish ontime'.split())
assert not win.duplicated(['scene','lim','mode','order']).any()
win.to_csv(g/'deliveries.csv',index=False)
assert (win.groupby(['lim','mode']).size()==summary['cargo']).all()
summary['ontime']=win.groupby(['lim','mode']).ontime.sum()
print(summary[['cargo','ontime']].to_string())
summary.to_csv(g/'totals.csv')
results=[]
for lim in (0,5):
 for a,b in [('free','start'),('start','both'),('free','both')]:
  pairs=[(names[j,lim,a],names[j,lim,b]) for j in sorted(refs)]
  dif=np.array([len(q)-len(p) for p,q in pairs])
  ci=np.quantile(np.random.default_rng(261213).choice(dif,(20000,32)).mean(axis=1),[.025,.975])
  results.append([lim,a,b,dif.mean(),*ci,sum(dif<0),sum(dif==0),sum(dif>0),sum(len(p&q) for p,q in pairs)])
m=pd.DataFrame(results,columns='lim before after delta lo hi fewer same more common'.split())
print(m.to_string(index=False));m.to_csv(g/'effects.csv',index=False)
