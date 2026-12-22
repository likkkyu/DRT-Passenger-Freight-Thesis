"""Pure passenger schedule followed by guarded cargo insertion; finite dispatch quota."""
from core import *
sys.path.insert(0,str(E/'audit_v2_20261126'))
from cached_insertion import best_insertion
from functools import lru_cache
def schedule(e):
 @lru_cache(maxsize=5000)
 def clock(r):
  s=e.s;w=s['time_windows'];d=e.distance
  t=max(10,w[r[0]-1][0]-d[0][r[0]]/25)
  u=0;start={};ride={};late=set()
  for v in r:
   arrival=t+d[u][v]/25
   t=max(arrival,w[v-1][0])
   if v<=50:start[v]=t
   elif s['node_type'][v-1]==1:
    ride[v-50]=(start[v-50],t-start[v-50]-.05,t)
   elif arrival>w[v-1][1]+1e-4:late.add(v-50)
   t+=.05;u=v
  return ride,late
 return clock
def build(e,orders):
 routes=[]
 for o in orders:
  trial=best_insertion(e,routes,o)
  if trial is not None:routes=trial
 while any(len(r)<8 for r in routes):
  i=min((i for i,r in enumerate(routes) if len(r)<8),key=lambda i:(len(routes[i]),i))
  for o in routes.pop(i):
   if o<=50:
    trial=best_insertion(e,routes,o,existing_only=True)
    if trial is not None:routes=trial
 return routes
def operate(x,orders,c,p,limit=5):
 e=RouteEngine(x,c,p)
 clock=schedule(e)
 rank=sorted(range(1,51),key=lambda i:(e.s['time_windows'][i-1][1],i))
 pax=[i for i in rank if e.s['node_type'][i-1]==1]
 cargo=[i for i in rank if i not in pax]
 original=build(e,pax)
 ref={i:t for r in original for i,t in clock(r)[0].items()}
 routes=original.copy()
 declined=[]
 priority=[i for i in orders if i in cargo]+[i for i in cargo if i not in orders]
 assert sorted(priority)==sorted(cargo)
 for o in priority:
  best=None
  for k,r in enumerate(routes):
   for a in range(len(r)+1):
    one=r[:a]+(o,)+r[a:]
    for b in range(a+1,len(one)+1):
     z=one[:b]+(o+50,)+one[b:]
     if e.route(z) is None:continue
     times,late=clock(z)
     if late:continue
     if limit is not None and any(t[0]<ref[i][0]-1e-4 or any(v-u>limit/60+1e-4 for v,u in zip(t,ref[i])) for i,t in times.items()):continue
     trial=routes.copy();trial[k]=z
     score=e.cost(trial)['objective']
     if best is None or score<best[0]:best=score,trial
  if best:routes=best[1]
  else:declined.append(o)
 extras=build(RouteEngine(x,c,p,vehicles=9-len(original)),declined)
 assert all(tuple(i for i in r if (i-1)%50+1 in pax)==o for r,o in zip(routes,original))
 after={i:t for r in routes for i,t in clock(r)[0].items()}
 assert after.keys()==ref.keys()
 changes=[[60*(v-u) for v,u in zip(t,ref[i])] for i,t in after.items()]
 violations=sum(int(t[0]<-.006 or max(t)>5.006) for t in changes)
 if limit==5:assert not violations
 result=verify(x,e.actions(routes+extras),c,p)
 pure=e.cost(original)
 shared=e.cost(routes)
 return dict(original=original,shared=routes,extra=extras,passenger_requests=len(pax),accepted=len(ref),unplanned=len(pax)-len(ref),breach=violations,max_pick_delay=max([0]+[t[0] for t in changes]),cargo_shared=len(cargo)-len(declined),cargo_extra=sum(len(r)//2 for r in extras),extra_ontime=sum(len(r)//2-len(clock(r)[1]) for r in extras),trips=len(routes),added=len(extras),increment_km=shared['distance']-pure['distance'],increment_energy=shared['energy']-pure['energy'],extra_km=result['distance']-shared['distance'],total=result)
