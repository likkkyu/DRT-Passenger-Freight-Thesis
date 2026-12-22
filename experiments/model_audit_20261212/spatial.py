from audit_static import *
import itertools
pool=load(road)
root=exp/'ch4_20261210'
out=[];sums=np.zeros(3)
for x in read(root/'results.json')[2::12]:
 i=x['scene'];a=arrays(pool[i]);km=a[0];ref=x['passenger_routes'];times=replay(a,ref)[1]
 for v in x['orders']:
  best=float('inf');feasible=0;ok=0;total=0
  for r in ref:
   prev=sum(km[u,w] for u,w in zip([0]+r,r+[0]))
   old={j:times[j] for j in r if j<=50}
   for q,b in itertools.combinations(range(len(r)+2),2):
    z=r.copy();z.insert(q,v);z.insert(b,v+50)
    best=min(best,sum(km[u,w] for u,w in zip([0]+z,z+[0]))-prev);total+=1
    try:c,served,*_=replay(a,[z])
    except AssertionError:continue
    feasible+=1
    if diff(old,served)[:,0].max()<=5.006:ok+=1
  out.append([i,v,best,total,feasible,ok,int(any(v in r for r in x['routes']))])
df=pd.DataFrame(out,columns='scene order extra positions base guarded selected'.split())
df['feas']=df.guarded>0;df['baseok']=df.base>0
df['near']=df.groupby('scene').extra.rank(method='first')<=df.groupby('scene').extra.transform('size')//2
df.to_csv('spatial.csv',index=False)
print(df.groupby('near')[['extra','feas','baseok','selected']].agg(['size','mean','sum']).to_string())
k=df.groupby(['scene','near']).feas.mean().unstack();d=(k[True]-k[False]).values
print('paired',d.mean(),np.percentile(np.random.default_rng(261212).choice(d,(10000,32)).mean(1),[2.5,97.5]))
