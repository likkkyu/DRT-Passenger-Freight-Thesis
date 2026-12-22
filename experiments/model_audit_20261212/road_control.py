from controlled import *
from run_shenzhen_calibrated_dynamic import RoadThresholdEngine,ROAD
gps=exp/'real_demand_calibration_20261126/formal_cases'
B=read(ROAD/'formal_p1_v1/plan.json')
data=load(gps/'cases.pt')
assert hashlib.sha256((gps/'cases.pt').read_bytes()).hexdigest()==read(gps/'manifest.json')['case_sha256']
def case(i):
 s=data[i];km,m,w,p,f=arrays(s);a=(km,km*2.4,w,p,f)
 rel,dead=flow(a,i+2026112613);old=read(root/f'shenzhen_gps_{i:03}.json')
 for v in rel:near(rel[v],old['releases'][str(v)]);near(dead[v],old['deadlines'][str(v)])
 ans=[];init=None
 for arm,label in [('locked','D0'),('insertion','D1-SP-5'),('resequence','D2-SP-5')]:
  sim=Trial(RoadThresholdEngine(s,B['physical_config'],B['normalization_profile'],vehicles=9),rel,[()]*5,arm,minimum_orders=4,turnaround=5.,answer_deadlines=dead,admission='hold_50',plan_pool_size=1,scheduling='earliest')
  sim.limit=1500;sim.numbers=[];sim.guard=True
  def counted(*args,**kw):
   sim.ntry+=1;return original(*args,**kw)
  ds.replay_suffix=counted
  try:ev=sim.run()
  finally:ds.replay_suffix=original
  if init is None:init=sim.init
  assert sim.init==init
  ids=[e['node']-50 for e in ev if e['event']=='service' and e['node']>50]
  r=dict(log=ev,promises={str(k):v for k,v in sim.service_promises.items()},cap=5,minimum=4,budget_seconds=None,completed=len(ids),dynamic_completed=sum(rel[v]>0 for v in ids),active_insertions=sum(e['event']=='accept' and 'plan_pool' in e for e in ev),trips=sum(e['event']=='trip_start' for e in ev),epochs=[])
  z=audit(a,rel,dead,0,0,0,label,r,sim.init,counted_mode=True)
  ans.append(dict(scene=i,arm=label,**z))
  with gzip.open(f'extra_events/road-{arm}-{i}.json.gz','wt') as out:json.dump(dict(result=r,trials=sim.numbers,initial=init),out,default=lambda a:a.item())
 return ans
if __name__=='__main__':
 with Pool(3) as pool:
  z=pd.DataFrame([r for rs in pool.map(case,range(32)) for r in rs]);z.to_csv('road_control.csv',index=False)
  print(z.groupby('arm')[['dyn','dynF','allOK','over5','pax','long','trip']].sum())
  for key in ['dyn','dynF','allOK']:
   h=z.pivot(index='scene',columns='arm',values=key)
   for b,c in zip(['D0','D1-SP-5'],['D1-SP-5','D2-SP-5']):
    d=(h[c]-h[b]).values;print(key,c,d.mean(),np.percentile(np.random.default_rng(261212).choice(d,(10000,32)).mean(1),[2.5,97.5]))
