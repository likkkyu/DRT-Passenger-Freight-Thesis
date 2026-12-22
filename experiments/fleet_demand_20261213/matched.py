import sys
from pathlib import Path
t=Path(__file__).parent
sys.path[:0]=[str(Path('experiments/model_audit_20261212').resolve()),str(t/'fleet')]
from audit_static import arrays,load,road,exp,read,replay,np,pd
from check import match
from reference_check import route,fleet
rows=[];pax=[]
for i,s in enumerate(load(road)):
 a=arrays(s);km,tm,w,p,f=a
 z=dict(w=w[1:],p=np.rint(p[1:]).astype(int),f=np.rint(f[1:]).astype(int),a={(j,k):(km[j,k],tm[j,k])for j in range(101) for k in range(101)})
 r=read(exp/f'shenzhen_low_carbon_20261119/matched_formal_20261126/instance_{i:03}.json')
 ids=r['matched_orders'];n=len(ids);before=None
 for k in ['separated','shared']:
  routes=[[ids[(v-1)%n]+1+50*(v>n)for v in q]for q in r['matched'][k]['routes']]
  cost,b,g,*_=replay(a,routes);assert set(b)|g==set(j+1 for j in ids) and cost['completed']==n
  q=[route(z,v) for v in routes]
  if k=='separated':
   assert all(not y['pax']or not y['freight']for y in q);before=b
  for u,(st,ride) in b.items():
   if k=='shared':pax.append(dict(scene=i,order=u,delta_pickup=st-before[u][0],delta_ride=ride-before[u][1]))
  assert match(q)==fleet(q)[0]
  assert abs(sum(v['km']for v in q)-cost['distance'])<1e-6
  rows.append(dict(scene=i,policy=k,orders=n,freight=len(g),pax=len(b),trips=len(q),vehicles=match(q),km=cost['distance'],energy=cost['energy'],ride=np.mean([v[1]for v in b.values()]),ok=sum(sum(v['freight'].values())for v in q)))
df=pd.DataFrame(rows);ps=pd.DataFrame(pax)
df.to_csv(t/'matched.csv',index=False);ps.to_csv(t/'matched_pax.csv',index=False)
x,y=[df[df.policy==k].set_index('scene').drop(columns='policy') for k in ['separated','shared']]
v=x-y
print(pd.DataFrame([x.mean(),y.mean(),v.mean(),(v>1e-6).sum(),(v<-1e-6).sum()],index=['split','shared','saved','better','worse']).T)
print('trips fewer & fleet more',sum((v.trips>0)&(v.vehicles<0)),'km less and fleet up',sum((v.km>1e-6)&(v.vehicles<0)))
print('pax',len(ps),(ps.delta_pickup>5.006).sum(),(ps.delta_ride>5.006).sum(),sum((ps.delta_ride>5.006)|(ps.delta_pickup>5.006)))
for d in [0,5,10]:
 print(d,(ps.delta_ride>d+.006).sum())
print('CI',np.quantile(v.vehicles.to_numpy()[np.random.default_rng(261210).integers(128,size=(20000,128))].mean(1),[.025,.975]))
