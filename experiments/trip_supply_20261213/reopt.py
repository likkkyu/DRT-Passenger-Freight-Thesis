from pathlib import Path
from ortools.linear_solver import pywraplp as glp
from reassign import g,inputs
import time,gzip,json,math
from collections import defaultdict
def calc(z,rr):
 t=time.monotonic();nv=len(z['ref']);n=len(z['tar']);i=z['i']
 lookup=set();sets=[]
 for k,l,r in rr:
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
  lookup.add((k,frozenset(seen)));sets.append(seen)
 for k,r in enumerate(z['ref']):assert (k,frozenset(v for v in r if v<=50)) in lookup
 solver=glp.Solver.CreateSolver('GLOP')
 solver.SetSolverSpecificParametersAsString("use_dual_simplex: true\nuse_preprocessing: false")
 trip=[solver.Constraint(0,1) for _ in z['ref']];pax={v:solver.Constraint(0,1) for v in z['tar']}
 total=solver.Constraint(0,nv);cover=solver.Constraint(0,n);obj=solver.Objective();obj.SetMinimization();xs=[]
 for (k,l,r),who in zip(rr,sets):
  x=solver.NumVar(0,1,'');xs.append(x)
  for v in who:pax[v].SetCoefficient(x,1.)
  trip[k].SetCoefficient(x,1.);total.SetCoefficient(x,1.);cover.SetCoefficient(x,len(who));obj.SetCoefficient(x,-len(who))
 def opt(count,target):
  total.SetBounds(count,count)
  cover.SetBounds(0,n) if target is None else cover.SetBounds(target,target)
  best=math.inf;sol=None;nodes=0;root=None
  def solve():
   nonlocal nodes,best,sol,root
   nodes+=1
   status=solver.Solve()
   if status==glp.Solver.INFEASIBLE:return
   assert status==glp.Solver.OPTIMAL,(i,status)
   bound=obj.Value()
   if target is None:bound=math.ceil(bound-1e-6)
   if nodes==1:root=bound
   if bound>=best-1e-7:return
   vals=[(abs(.5-v),j,v) for j,x in enumerate(xs) if (v:=x.solution_value())>1e-7]
   if not vals:return
   diff,j,v=min(vals)
   if diff>=.4999999:
    keep=sorted(u for _,u,q in vals if q>.5)
    assert len(keep)==count and len({rr[u][0] for u in keep})==count
    ss=[a for u in keep for a in sets[u]]
    assert len(ss)==len(set(ss)) and (target is None or len(ss)==target)
    cost=-len(ss) if target is None else sum(rr[u][1] for u in keep)
    assert abs(cost-bound)<1e-5
    if cost<best:best=cost;sol=keep
    return
   for fixed in [1,0]:
    xs[j].SetBounds(fixed,fixed);solve();xs[j].SetBounds(0,1)
    if best-1e-7<=bound:break
  solve()
  assert sol is not None
  return best,sol,nodes,root
 value,_,nodes,bound=opt(nv-1,None);nless=-value
 for x,(_,l,_) in zip(xs,rr):obj.SetCoefficient(x,l)
 plans=[]
 for count,goal in [(nv-1,nless),(nv,n)]:
  best,sol,calls,lb=opt(count,goal)
  rows=sorted(rr[u] for u in sol)
  left=sorted(set(z['tar'])-set(v for _,_,path in rows for v in path if v<=50))
  assert len(left)==n-goal
  plans.append(dict(scene=i,ids=[k for k,l,r in rows],unserved=left,routes=[r for k,l,r in rows],miss=len(left),km=best,root_km=lb,cost_nodes=calls,coverage_nodes=nodes,root_coverage=-bound,columns=len(rr)))
 print(i,n-nless,nodes,[p['cost_nodes'] for p in plans],round(time.monotonic()-t,2),flush=True)
 (g/'flex'/f'{i:03}.json').write_text(json.dumps(plans))
 return plans
if __name__=='__main__':
 (g/'flex').mkdir(exist_ok=True)
 data=defaultdict(list)
 with gzip.open(g/'routes.gz','rt') as f:
  for s in f:
   i,k,c,*r=s.split();data[int(i)].append((int(k),float(c),list(map(int,r))))
 plans=[calc(z,data[z['i']]) for z in inputs()]
 print('missed',sum(p[0]['miss'] for p in plans))
