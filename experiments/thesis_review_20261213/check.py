from pathlib import Path
import sys,json
import pandas as pd,numpy as np
h=Path(__file__).resolve().parent
sys.path.insert(0,str(h.parent/'model_audit_20261212'))
from audit_static import arrays,load,road,replay,diff
data=load(road)
rows=json.loads((h/'joint.json').read_text())
stats=[];orders=[];previous={};assigned={}
for x in rows:
 i=x['scene'];a=arrays(data[i]);km,tm,w,p,f=a
 b,r=x['b'],x['h']; routes=x['routes'];ref=x['passenger_routes']
 if i not in previous:previous[i]=(ref,x['orders'])
 assert previous[i]==(ref,x['orders'])
 assert len(routes)==len(ref)
 o,pa,goods,*_=replay(a,ref)
 y,pb,items,*_=replay(a,routes)
 assigned[b,r,i]=items
 assert not goods and len(items)==x['cargo'] and items<=set(x['orders'])
 assert abs(y['energy']-o['energy']-x['energy'])<1e-6
 assert abs(y['distance']-o['distance']-x['km'])<1e-6
 ds=diff(pa,pb)
 assert np.allclose(ds.mean(0),x['delay'],atol=1e-7,rtol=0)
 assert np.allclose(np.percentile(ds,90,axis=0),x['p90'],atol=1e-7,rtol=0)
 assert (ds.max(0)<=[b+.0060001,r+.0060001]).all()
 count=0;seen=set()
 for trip,(s,q) in enumerate(zip(ref,routes)):
  assert s==[v for v in q if p[v]]
  pax=set();c=set();withp=set()
  for j,v in enumerate(q):
   active=pax if p[v] else c
   if v<=50:active.add(v)
   else:active.remove(v-50)
   if j+1<len(q) and km[v,q[j+1]]>0 and pax:withp.update(c)
  assert not c and not pax
  for v in q:
   if f[v] and v<=50:
    seen.add(v)
    mode='overlap' if v in withp else 'before' if q.index(v+50)<q.index(s[0]) else 'after' if q.index(v)>q.index(s[-1]) else 'between'
    orders.append((i,b,r,trip,v,mode))
  count+=len(withp)
 assert seen==items
 stats.append([i,b,r,len(items),count,x['km'],x['energy'],len(ref),len(pa),*ds.mean(0),*ds.max(0),sum(ds[:,0]>5.006),sum(ds[:,1]>5.006),sum(ds[:,0]>.006),sum(ds[:,1]>.006)])
v=pd.DataFrame(stats,columns='scene b h cargo overlap km kwh trips pax delay ride maxdelay maxride late5 extra5 late0 extra0'.split())
z=pd.DataFrame(orders,columns='scene b h trip order mode'.split())
assert not v.duplicated(['scene','b','h']).any() and len(v)==384 and v.scene.nunique()==32
v.to_csv(h/'scenes.csv',index=False);z.to_csv(h/'orders.csv',index=False)
sm=v.groupby(['b','h']).agg({'cargo':['sum','mean'],'overlap':'sum','km':'mean','kwh':'mean','trips':'sum','pax':'sum','delay':'mean','ride':'mean','maxdelay':'max','maxride':'max','late5':'sum','extra5':'sum','late0':'sum','extra0':'sum'})
assert (sm['pax','sum']==958).all() and (sm['trips','sum']==171).all()
print(sm.round(5).to_string())
print(z.groupby(['b','h','mode']).size().unstack(fill_value=0).to_string())
comparisons=[]
for before,after in [((5,999),(5,5)),((999,5),(5,5)),((0,0),(5,5)),((0,0),(0,5)),((0,0),(5,0)),((5,0),(5,5)),((0,5),(5,5)),((0,999),(0,0)),((999,0),(0,0))]:
 vals=[];lost=gain=repeat=0
 for i in sorted(previous):
  old,new=assigned[*before,i],assigned[*after,i]
  lost+=len(old-new);gain+=len(new-old);repeat+=len(old&new);vals.append(len(new)-len(old))
 x=np.array(vals)
 boot=np.random.default_rng(261213).choice(x,(20000,32)).mean(1)
 comparisons.append([*before,*after,x.mean(),*np.quantile(boot,[.025,.975]),sum(x<0),sum(x==0),sum(x>0),lost,gain,repeat])
c=pd.DataFrame(comparisons,columns='b0 h0 b1 h1 mean lo hi fewer equal more lost gain retained'.split())
print(c.to_string(index=False));c.to_csv(h/'comparison.csv',index=False)
