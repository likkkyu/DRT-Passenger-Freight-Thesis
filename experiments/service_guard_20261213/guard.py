"""Same count-limited simulator as Table 5-11. Only prospective acceptance filters vary."""
import sys,os
from pathlib import Path
h=Path(__file__).resolve().parent;prior=h.parent/'model_audit_20261212'
sys.path.insert(0,str(prior))
from controlled import *
class Guard(Trial):
 def _guard_candidate(self,now,vehicle,cert,source,route):
  if not super()._guard_candidate(now,vehicle,cert,source,route):return False
  if self.level==1:return True
  pred=dict(zip(cert.nodes,cert.starts))
  for v,t in pred.items():
   if v<=50:continue
   b=v-50
   if not self.passenger[b] or b not in self.service_promises:continue
   pr=self.service_promises[b]
   if b in pred:pt=pred[b]
   elif vehicle.locked_node==b:pt=vehicle.locked_start
   else:pt=vehicle.onboard[b]-3
   if self.level==3 and pt<pr['pickup_start']-5.006:return False
   if t-pt>max(pr['delivery_arrival'],self.lower[v])-pr['pickup_start']+5.006:return False
  return True
def one(job):
 i,arm,level=job
 s=samples[i];a=arrays(s);rel,dead=flow(a,i+27112732)
 sim=Guard(ThresholdEngine(s,C,PROFILE,4,vehicles=9),rel,[()]*5,arm,minimum_orders=4,turnaround=5.,answer_deadlines=dead,admission='hold_50',plan_pool_size=1,scheduling='earliest')
 sim.level=level;sim.limit=1500;sim.numbers=[];sim.guard=True;sim.passenger=a[3];sim.lower=a[2][:,0]
 def counted(*args,**kw):
  sim.ntry+=1;return original(*args,**kw)
 ds.replay_suffix=counted
 try:ev=sim.run()
 finally:ds.replay_suffix=original
 assert sim.init==read(exp/f'ch5_20261210/fixed{i}.json')['initial']
 record=dict(events=ev,promises={str(k):v for k,v in sim.service_promises.items()},trials=sim.numbers)
 with (h/f'raw/{i:02d}-{arm}-{level}.json.gz').open('wb') as fp:
  fp.write(gzip.compress(json.dumps(record,separators=(',',':')).encode(),mtime=0))
 return job,len(ev),sum(sim.numbers)
if __name__=='__main__':
 (h/'raw').mkdir(exist_ok=True)
 jobs=[(i,t,g) for i in range(32) for t in ['insertion','resequence'] for g in [1,2,3]]
 if len(sys.argv)>1:
  for j in jobs[:6]:print(one(j),flush=True)
 else:
  with Pool(4) as pool:
   for n,r in enumerate(pool.imap(one,jobs),1):print(n,r,flush=True)
