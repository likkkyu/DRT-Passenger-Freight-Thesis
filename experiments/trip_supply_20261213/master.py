from reassign import inputs,g
import numpy as np,scipy.sparse as sparse
from scipy.optimize import milp,LinearConstraint,Bounds
import gzip,json,sys,time
from collections import defaultdict
from multiprocessing import Pool
def calc(z):
 i=z['i'];nv=len(z['ref']);n=len(z['tar'])
 t=time.monotonic();routes=[]
 with gzip.open(g/'routes.gz','rt') as stream:
  for line in stream:
   if not line.startswith(str(i)+' '):continue
   _,k,s,*r=line.split();r=list(map(int,r));k=int(k)
   routes.append((k,float(s),r))
 cols=[];ix=[];rows=[];dist=[];size=[];lookup=set()
 for j,(k,l,r) in enumerate(routes):
  u=0;dep=a=z['dep'][k];on={};seen=set();w=b=0
  for v in r:
   b+=z['d'][u][v]
   a=max(a+z['m'][u][v],z['tar'][v] if v<=50 else z['lo'][v]);u=v
   w+=z['p'][v];assert 0<=w<=15
   if v<=50:
    assert v not in seen and a<=min(z['tar'][v]+5,z['hi'][v])+.0060001 and len(on)<6
    on[v]=a+3;seen.add(v)
   else:assert a-on.pop(v-50)<=z['bound'][v-50]+.0060001
   a+=3
  assert abs(b+z['d'][u][0]-l)<1e-6 and a+z['m'][u][0]<=min(dep+180,360)+.0060001
  assert len(seen)>=4 and not on and w==0 and (k,frozenset(seen)) not in lookup
  lookup.add((k,frozenset(seen)))
  rows.extend([k,*[nv+x for x in sorted(seen)]])
  ix.extend([j]*(1+len(seen)));dist.append(l);size.append(len(seen))
 for k,r in enumerate(z['ref']):assert (k,frozenset(v for v in r if v<=50)) in lookup
 A=sparse.csc_matrix((np.ones(len(ix)),(rows,ix)),shape=(nv+51,len(routes)))
 size=np.array(size,dtype=float);dist=np.array(dist);ones=np.ones_like(size)
 def solve(obj,trip,served):
  m=milp(obj,integrality=ones,bounds=Bounds(0,1),constraints=[LinearConstraint(A,-np.inf,1),LinearConstraint(ones,trip,trip),LinearConstraint(size,served,n)],options=dict(mip_rel_gap=0,time_limit=180))
  assert m.success and abs(m.mip_dual_bound-m.fun)<1e-4,(i,m.message,m.fun,m.mip_dual_bound)
  return m
 first=solve(-size,nv-1,0)
 kept=-round(first.fun);out=[]
 for count,served in [(nv-1,kept),(nv,n)]:
  m=solve(dist,count,served)
  take=sorted(routes[j] for j in np.where(m.x>.5)[0])
  assert len(set(k for k,l,r in take))==len(take)==count
  who=[v for k,l,r in take for v in r if v<=50]
  assert len(set(who))==len(who)==served
  left=sorted(set(z['tar'])-set(who));ids=[k for k,l,r in take]
  out.append(dict(scene=i,miss=len(left),km=m.fun,lb=m.mip_dual_bound,unserved=left,ids=ids,routes=[r for k,l,r in take],best_coverage=served,upper_coverage=(-first.mip_dual_bound if count<nv else n),ncol=len(routes)))
 print(i,n,kept,n-kept,round(out[1]['km']-out[0]['km'],2),round(time.monotonic()-t,2),flush=True)
 (g/'chosen'/f'{i:03}.json').write_text(json.dumps(out))
 return out
if __name__=='__main__':
 (g/'chosen').mkdir(exist_ok=True)
 with Pool(3) as pool:res=pool.map(calc,inputs(),chunksize=1)
 print('total missed',sum(x[0]['miss'] for x in res))
