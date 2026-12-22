from create import *
from audit import audit,replay
import math
cfg=ac.audit_config(c,50,9)
rows=fresh(261221913,64)
n=0
for rel,h in read(L/'lock.json').items():assert sha(E.parent/rel)==h
for s in [241,523,809]:
 cases=read(L/f'result_{s}.json')
 assert len(cases)==64
 for i,case in enumerate(cases):
  x=rows[i]
  e=RouteEngine(x,c,p)
  b=read(L/'cases'/f'{i:03d}.json')
  orig=b['original'];k=len(orig)
  pure=replay(x,orig)[0]
  def check(r):
   a=r['routes']
   v=audit(x,e.actions(a),cfg)
   assert not v['violations'] and not v['unfulfilled']
   assert k<=len(a)<=9 and min(map(len,a))>=8
   assert [[j for j in route if (j-1)%50+1 in pure] for route in a[:k]]==orig
   assert abs(e.cost(a)['objective']-r['J'])<1e-6
   times,g,late,km,_=replay(x,a[:k])
   others,f,delayed,ekm,_=replay(x,a[k:])
   assert not others and not late and times.keys()==pure.keys()
   assert all((times[j]-pure[j])[0]>=-.006 and max(times[j]-pure[j])<=5.006 for j in times)
   assert len(g)==r['shared'] and len(a)-k==r['added'] and r['total']==len(g|f)==r['ontime']+len(delayed)
   used=direct=0
   for z in a[:k]:
    for j in set(z)&g:
     weight=float(x['demand_cargo'][j-1])
     direct+=20*weight*e.distance[j][j+50]
     used+=weight*sum(e.distance[z[t]][z[t+1]] for t in range(z.index(j),z.index(j+50)))
   assert abs(100*used/km-r['util'])<1e-5 and abs(direct-r['work'])<1e-5
   return g|f,(g|f)-delayed
  base=case['deadline']
  required,due=check(base)
  for r in case.values():
   delivered,on=check(r)
   assert required<=delivered and due<=on and r['shared']>=base['shared'] and r['added']<=base['added']
   n+=1
print('passed',n)
