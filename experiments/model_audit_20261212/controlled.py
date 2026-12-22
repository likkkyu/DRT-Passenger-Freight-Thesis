"""Use the same limit on insertion trial replays in each decision. No timing or tree modifications."""
from audit_dynamic import *
sys.path.insert(0,str(src))
from run_dynamic_stochastic_epoch import ThresholdEngine,C,PROFILE
from dynamic_events import DynamicSimulator
import dynamic_suffix as ds
from multiprocessing import Pool
torch.set_num_threads(1)
root=src/'dynamic_equal_epoch_budget_20261127'
samples=load(root/'cases.pt')
original=ds.replay_suffix
class Trial(DynamicSimulator):
 def _decision_epoch(self,now):
  self.commitment_diagnostics=True;self.ntry=0
  self.keep_searching=(lambda:self.ntry<self.limit) if now>0 else None
  try:
   super()._decision_epoch(now)
   if not now:self.init=[list(v.remaining) for v in self.vehicles.values()]
   else:
    self.numbers.append(self.ntry);assert self.ntry<=self.limit
  finally:self.keep_searching=None;self.commitment_diagnostics=False
 def _guard_candidate(self,now,vehicle,cert,source,route):
  return not self.guard or all(t<=self.service_promises[v]['pickup_start']+5.006 for v,t in zip(cert.nodes,cert.starts) if v<=50 and self.sample['node_type'][v-1]==1 and v in self.service_promises)
def run(job):
 i,arm,guard,limit=job
 s=samples[i];a=arrays(s);rel,dead=flow(a,i+27112732)
 def simulate(s):
  sim=Trial(ThresholdEngine(s,C,PROFILE,4,vehicles=9),rel,[()]*5,arm,minimum_orders=4,turnaround=5.,answer_deadlines=dead,admission='hold_50',plan_pool_size=1,scheduling='earliest')
  sim.limit=limit;sim.numbers=[];sim.guard=guard
  def counted(*args,**kw):
   sim.ntry+=1;return original(*args,**kw)
  ds.replay_suffix=counted
  try:ev=sim.run()
  finally:ds.replay_suffix=original
  return sim,ev
 sim,ev=simulate(s)
 assert sim.init==read(exp/f'ch5_20261210/fixed{i}.json')['initial']
 if i<8 and limit==500:
  # Swap only locations of orders still invisible at minute 90, holding request clocks fixed
  hidden=[j-1 for j in rel if rel[j]>90]
  assert len(hidden)>1
  other={**s,'loc':s['loc'].clone()}
  for h in [0,50]:
   ids=[v+h for v in hidden];other['loc'][ids]=s['loc'][ids[::-1]]
  alt,log=simulate(other)
  assert [e for e in ev if e['time']<=90]==[e for e in log if e['time']<=90]
 pick={e['node']:e['start'] for e in ev if e['event']=='service' and e['node']<=50 and a[3][e['node']]}
 deliv={e['node']-50:e for e in ev if e['event']=='service' and e['node']>50 and e['finish']<=360+1e-7}
 delay=[t-sim.service_promises[v]['pickup_start'] for v,t in pick.items()]
 assert not guard or max(delay)<=5.0060001
 checkname=('D1-SP' if arm=='insertion' else 'D2-SP')+('-5' if guard else '')
 row=dict(log=ev,promises={str(k):v for k,v in sim.service_promises.items()},cap=5,minimum=4,budget_seconds=None,completed=len(deliv),dynamic_completed=sum(rel[v]>0 for v in deliv),active_insertions=sum(e['event']=='accept' and 'plan_pool' in e for e in ev),trips=sum(e['event']=='trip_start' for e in ev),epochs=[])
 q=audit(a,rel,dead,0,0,0,checkname,row,sim.init,counted_mode=True)
 assert len(pick)==q['pax'] and q['over5']==sum(t>5.006 for t in delay)
 folder=Path(__file__).parent/'extra_events';folder.mkdir(exist_ok=True)
 with gzip.open(folder/f'{type(sim).__name__}-{arm}-{guard}-{limit}-{i}.json.gz','wt') as file:json.dump(dict(events=ev,promises=sim.service_promises,trials=sim.numbers),file)
 return dict(scene=i,arm=arm,guard=int(guard),limit=limit,trials=sum(sim.numbers),rounds=len(sim.numbers),capped=sim.numbers.count(limit),pax=len(pick),over=sum(t>5.006 for t in delay),dyn=sum(rel[v]>0 for v in deliv),dynF=sum(rel[v]>0 and not a[3][v] for v in deliv),allOK=sum(not a[3][v] and e['arrival']<=a[2][v+50,1]+.006 for v,e in deliv.items()),prefix=int(i<8 and limit==500))
if __name__=='__main__':
 with Pool(3) as pool:
  for b in [500,1500]:
   D=pd.DataFrame(pool.map(run,[(i,arm,g,b) for i in range(32) for g in [0,1] for arm in ['insertion','resequence']],chunksize=2))
   print(D.groupby(['arm','guard']).sum().to_string(),flush=True)
   D.to_csv(f'control{b}.csv',index=False)
