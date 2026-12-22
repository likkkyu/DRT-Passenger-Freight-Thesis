"""Exploratory one-trip removal; retain all previous order IDs and on-time deliveries."""
from create import *
from audit import replay,audit
import pandas as pd
def attempt(s,r,orig,extra):
 e=s.e;clk=s.clock;k=len(orig)
 z=[tuple(a) for a in r['routes']]
 before={i:t for route in orig for i,t in clk(route)[0].items()}
 late=set().union(*(clk(a)[1] for a in z))
 pool=[v for v in z.pop(k+extra) if v<=50]
 for order in [pool,sorted(pool,key=lambda i:e.s['time_windows'][i-1][1]),list(reversed(pool))]:
  cand=list(z)
  for o in order:
   best=None
   for j,route in enumerate(cand):
    for a in range(len(route)+1):
     v=route[:a]+(o,)+route[a:]
     for b in range(a+1,len(v)+1):
      new=v[:b]+(o+50,)+v[b:]
      if not e.route(new):continue
      times,delayed=clk(new)
      if not delayed<=late or (j<k and delayed):continue
      if any(t[0]<before[i][0]-.0001 or max(x-y for x,y in zip(t,before[i]))>5/60+.0001 for i,t in times.items()):continue
      score=(j>=k,e.route(new)['distance']-e.route(route)['distance'])
      if best is None or score<best[0]:best=score,j,new
   if best is None:break
   cand[best[1]]=best[2]
  else:return cand
 return None
rows=fresh(261221913,64)
plans=[read(L/f'result_{seed}.json') for seed in (241,523,809)]
results=[];witness=[]
for i,x in enumerate(rows):
 s=Scene(x,read(L/'cases'/f'{i:03d}.json'),None)
 orig=s.pax;k=len(orig)
 cache={}
 for method in ['load','new','deadline','count']:
  for seed,plan in zip((241,523,809),plans):
   r=plan[i][method];rs=r['routes']
   key=tuple(map(tuple,rs))
   if key not in cache:
    win=None
    for j in sorted(range(r['added']),key=lambda j:len(rs[k+j])):
     win=attempt(s,r,orig,j)
     if win:break
    if win:
     assert len(win)==len(rs)-1 and sorted(sum(map(list,win),[]))==sorted(sum(rs,[]))
     v=audit(x,s.e.actions(win),ac.audit_config(c,50,9))
     assert not v['violations'] and not v['unfulfilled']
     assert replay(x,win)[2]<=replay(x,rs)[2] and not replay(x,win[:k])[2]
     after=replay(x,win)[0];before=replay(x,orig)[0]
     assert before.keys()==after.keys() and all((after[j]-before[j])[0]>=-.006 and max(after[j]-before[j])<=5.006 for j in after)
     witness.append(dict(method=method,seed=seed,scene=i,original=rs,repacked=win))
    cache[key]=win
   results.append(dict(scene=i,method=method,seed=seed,success=int(bool(cache[key])),added=r['added']))
df=pd.DataFrame(results)
df.to_csv(L/'drop.csv',index=False)
dump(L/'witness.json',witness)
print(df.groupby('method').success.agg(['mean','sum']))
print(df.groupby(['method','scene']).success.max().groupby(level=0).sum())
