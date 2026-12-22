"""Verify coverage and cost using LP relaxation and reduced-cost fixing."""
import numpy as np
from scipy.optimize import linprog,milp,LinearConstraint,Bounds
from scipy.sparse import csc_matrix,vstack
from reassign import inputs,g
import gzip,json,time
from collections import defaultdict
from multiprocessing import Pool
def solve(z):
 t=time.monotonic()
 i=z['i'];nv=len(z['ref']);n=len(z['tar'])
 cost=[];size=[];indices=[];ptr=[0];routes=[]
 with gzip.open(g/'routes.gz','rt') as f:
  for line in f:
   if not line.startswith(str(i)+' '):continue
   _,k,c,*r=line.split();k=int(k);r=list(map(int,r));cost.append(float(c));size.append(len(r)//2)
   routes.append((k,float(c),r))
   indices.extend([k]+[v+nv for v in r if v<=50]);ptr.append(len(indices))
 A=csc_matrix((np.ones(len(indices)),indices,ptr),shape=(nv+51,len(cost)))
 size=np.array(size,dtype=float);cost=np.array(cost);ones=np.ones(len(size))
 def opt(obj,tr,kept=None):
  E=csc_matrix([ones] if kept==None else [ones,size])
  rhs=np.array([tr] if kept==None else [tr,kept])
  a=linprog(obj,A,np.ones(A.shape[0]),E,rhs,method='highs-ds',options={'presolve':False})
  if a.status==2:return None
  assert a.success,a.message
  rc=np.maximum(0,a.lower.marginals);order=np.argsort(rc)
  def done(x):
   sel=np.flatnonzero(x>.5)
   assert np.max(A[:,sel].sum(axis=1))<=1 and len(sel)==tr and (kept is None or size[sel].sum()==kept)
   return sel,float(obj[sel].sum()),a.fun
  if np.max(abs(a.x-a.x.round()))<1e-6:return done(a.x)
  for k in sorted({min(q,len(order)) for q in [140,450,1500,len(order)]}):
   sub=order[:k];xx=milp(obj[sub],integrality=ones[sub],bounds=Bounds(0,1),constraints=[LinearConstraint(A[:,sub],-np.inf,1),LinearConstraint(E[:,sub],rhs,rhs)],options=dict(mip_rel_gap=0,presolve=False,time_limit=45))
   if xx.status==2:
    if k==len(order):return None
    continue
   if xx.x is None:continue
   if xx.success and (k==len(order) or rc[order[k]]>xx.fun-a.fun+1e-7 or xx.fun-a.fun<1e-7 or (kept is None and xx.fun<=np.ceil(a.fun-1e-6)+.00001)):
    x=np.zeros(len(size));x[sub]=xx.x
    return done(x)
  raise ValueError((i,tr,kept,a.fun))
 full=opt(cost,nv,n)
 E=csc_matrix([ones]);rhs=[nv-1]
 a=linprog(-size,A,np.ones(A.shape[0]),E,rhs,method='highs-ds',options={'presolve':False})
 assert a.success
 upper=int(np.floor(-a.fun+1e-6));reduced=opt(cost,nv-1,upper)
 if reduced is None:
  b=opt(-size,nv-1);upper=-round(b[1]);reduced=opt(cost,nv-1,upper)
 sol=[]
 for (sel,km,lp),count in [(reduced,upper),(full,n)]:
  take=sorted(routes[j] for j in sel);left=sorted(set(z['tar'])-{v for k,l,r in take for v in r if v<=50})
  assert len(left)==n-count
  sol.append(dict(scene=i,miss=len(left),km=km,lp=lp,unserved=left,ids=[k for k,c,r in take],routes=[r for k,c,r in take],best_coverage=count,lp_coverage=(-a.fun if count<n else n),ncol=len(routes)))
 print(i,n,upper,n-upper,round(-a.fun,4),round(full[1]-reduced[1],2),round(time.monotonic()-t,3),flush=True)
 (g/'optimal'/f'{i:03}.json').write_text(json.dumps(sol))
 return sol
if __name__=='__main__':
 (g/'optimal').mkdir(exist_ok=True)
 with Pool(2) as pool:res=pool.map(solve,inputs(),chunksize=1)
 print('total missed',sum(s[0]['miss'] for s in res))
