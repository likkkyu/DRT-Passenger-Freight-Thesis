"""Independent SCIP verifier for column selection using incumbents as cutoffs."""
from reassign import inputs,g
from pyscipopt import Model,quicksum,SCIP_PARAMSETTING
import time,gzip,json,sys
from collections import defaultdict
from multiprocessing import Pool
def check(z):
 i=z['i'];n=len(z['tar']);nv=len(z['ref'])
 start=time.monotonic()
 with gzip.open(g/'routes.gz','rt') as f:
  rr=[]
  for line in f:
   if line.startswith(str(i)+' '):
    _,k,c,*r=line.split();rr.append((int(k),float(c),list(map(int,r))))
 small,full=json.loads((g/'flex'/f'{i:03}.json').read_text())
 for tag,sol in [('max',small),('km',small),('km',full)]:
  m=Model();m.hideOutput()
  m.setPresolve(SCIP_PARAMSETTING.OFF);m.setHeuristics(SCIP_PARAMSETTING.OFF)
  m.setIntParam('parallel/maxnthreads',1)
  m.setRealParam('limits/time',60.)
  v=[];slots=defaultdict(list);riders=defaultdict(list);w=[];km=[]
  expected=dict(zip(sol['ids'],sol['routes']))
  inc=m.createSol()
  for j,(k,l,r) in enumerate(rr):
   x=m.addVar(vtype='B');v.append(x);w.append(len(r)//2);km.append(l)
   slots[k].append(x)
   for a in r:
    if a<=50:riders[a].append(x)
   if expected.get(k)==r:m.setSolVal(inc,x,1)
  for lst in slots.values():m.addCons(quicksum(lst)<=1)
  for lst in riders.values():m.addCons(quicksum(lst)<=1)
  m.addCons(quicksum(v)==len(expected))
  service=quicksum(h*x for h,x in zip(w,v))
  if tag=='max':
   m.setObjective(service,'maximize');value=n-sol['miss']
  else:
   m.addCons(service==n-sol['miss'])
   m.setObjective(quicksum(c*x for c,x in zip(km,v)),'minimize');value=sol['km']
  assert m.addSol(inc)
  m.optimize()
  assert m.getStatus()=='optimal' and abs(m.getObjVal()-value)<1e-5 and abs(m.getDualbound()-value)<1e-5,(i,tag,m.getStatus(),value,m.getDualbound())
  m.freeProb()
 print(i,n-small['miss'],small['km'],full['km'],round(time.monotonic()-start,3),flush=True)
 return 3
if __name__=='__main__':
 with Pool(3) as pool:print('SCIP optimal',sum(pool.map(check,inputs(),chunksize=1)))
