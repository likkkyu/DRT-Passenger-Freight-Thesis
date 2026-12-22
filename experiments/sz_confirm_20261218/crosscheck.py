"""Read all archived trajectories, count pickup/delivery events and reconcile outcomes."""
from pathlib import Path
from collections import Counter
import json,gzip,math
D=Path(__file__).resolve().parent
stats=Counter()
for i in range(288,352):
 plans=json.loads((D/f'plans/{i}.json').read_text())
 rows=json.load(gzip.open(D/f'results/{i}.gz'))
 base={}
 with gzip.open(D/f'results/{i}.jsonl.gz','rt') as f:
  for line,r in zip(f,rows,strict=True):
   a,k,s=json.loads(line);p=plans[a];j=s['rep'];g=a,j
   assert not p['bad'] and i==r['scene']==s['i'] and j==r['rep'] and k==r['policy'] and a==r['key']
   assert len(s['log'])==r['events'] and max(s['counts'])<=1500
   pickups={};delivered={};depart={};end={};load={};shared=set()
   for e in s['log']:
    act=e['event'];v=e.get('vehicle')
    if act=='trip_start':
     assert v not in depart
     depart[v]=e['time'];load[v]=set()
    elif act=='service':
     n=e['node']
     if n<=50:
      assert n not in pickups
      pickups[n]=v;load[v].add(n)
     else:
      assert n-50 not in delivered and pickups[n-50]==v
      delivered[n-50]=v;load[v].remove(n-50)
     cargo=load[v].intersection(p['cargo'])
     if load[v]-cargo:shared.update(cargo)
    elif act=='return':
     assert not load[v] and v not in end
     end[v]=e['time']
   assert pickups==delivered and min(Counter(pickups.values()).values())>=4
   assert depart.keys()==end.keys() and len(depart)==len(p['buffer'])==r['trip']
   assert r['accepted']==len(set(delivered)&set(p['cargo'])) and len(shared)==r['shared']
   pax={u:v for u,v in delivered.items() if u not in p['cargo']}
   assert pax=={u:v for v,route in enumerate(p['buffer']) for u in route if u<=50}
   ok={int(u) for u,d in r['pax_details'].items() if d[0]}
   if k=='B':base[g]=(depart,ok,r)
   dep,original,b=base[g]
   assert dep==depart and len(original-ok)==r['loss'] and len(ok-original)==r['gain']
   assert math.isclose(r['money'],8*r['cargo']-r['km']+b['km']-13.4*(r['overtime']-b['overtime']),abs_tol=1e-7)
   stats['trajectories']+=1;stats['events']+=len(s['log']);stats['trips']+=len(depart)
   stats['cargo']+=r['accepted'];stats['shared']+=r['shared'];stats['pax']+=r['pax']
   stats['budget_hits']+=r['caps'];stats['epochs']+=len(s['counts'])
   stats['cargo_after_close']+=r['accepted']-r['cargo']
 assert len(rows)==80*sum(not x['bad'] for x in plans.values())
print(dict(stats))
