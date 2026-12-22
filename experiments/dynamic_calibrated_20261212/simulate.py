"""Six controlled arms with fixed passenger commitments and online cargo only."""
from pathlib import Path
import gzip,json,time,sys,os,random,hashlib
from functools import lru_cache
from multiprocessing import Pool
HERE=Path(__file__).resolve().parent
EXP=HERE.parent
T=EXP.parent/'thesis_research_20261107'
sys.path[:0]=[str(T),str(EXP/'sz_replan_20261212')]
from common import scenes,setup,read,p,pool as samples, RoadRouteEngine,LognormalTravelField
from dynamic_travel import TravelMinutes
from dynamic_events import DynamicSimulator
from audit_dynamic_events import audit_dynamic_log
from dynamic_suffix import replay_suffix,InfeasibleSuffix
import dynamic_suffix as ds
from dynamic_pilot import release_protocol
plans={(r['scene'],r['arm']):r['ref'] for r in read(EXP/'sz_replan_20261212/plans.json')}
RELEASE=0
N=1500
class Online(DynamicSimulator):
    def _launch_depot_batches(self,now):
        # No additional departure and no reassignment between the fixed passenger trips.
        return
    def _decision_epoch(self,now):
        self.used=0
        self.keep_searching=lambda:self.used<self.limit
        super()._decision_epoch(now)
        assert self.used<=self.limit
        self.counts.append(self.used)
    def _guard_candidate(self,now,vehicle,certificate,source,route):
        if min(360.,vehicle.trip_departure+180.)-certificate.returned < self.reserve-.0060001:
            return False
        return all(t<=self.service_promises[v]['pickup_start']+5.0060001
                   for v,t in zip(certificate.nodes,certificate.starts)
                   if v<=50 and self.sample['node_type'][v-1]==1)
    def _commit_candidate(self,now,order,candidates):
        _,_,vid,suffix,cert,_=candidates[0]
        v=self.vehicles[vid]
        assert self._guard_candidate(now,v,cert,'',suffix)
        assert now>=self._admission_gate(order)-1e-7
        self.choices.append((now,order,vid,tuple(v.remaining),suffix,cert.starts,cert.returned))
        return super()._commit_candidate(now,order,candidates)
    def _active_options(self,state,plan,order):
        key=(state,plan,order)
        z=self.memo.get(key)
        if z is not None and self.used+z[0]<self.limit:
            self.used+=z[0]
            return z[1]
        b=self.used
        options=super()._active_options(state,plan,order)
        if self.used<self.limit:self.memo[key]=(self.used-b,options)
        return options

@lru_cache(4)
def case(i):
    x=next(r for r in scenes if r['scene']==i)
    d,tt,old,a=setup(x)
    raw=RoadRouteEngine(samples[i],p['config'],p['profile'],vehicles=9)
    calibrated=TravelMinutes.build(50,tt,direct=old)
    historical=TravelMinutes.build(50,old,direct=old)
    engine=calibrated.bind(raw)
    pax={v for r in x['ref'] for v in r if v<=50}
    flow,hi,_=release_protocol(raw.s,26121200+i+RELEASE*1000,1.,lead_min=60.,lead_max=150.)
    rel={v:0. for v in sorted(pax)}
    rel.update({v:flow[v] for v in sorted(x['cargo'])})
    dead={v:min(hi[v],t+45.) if t else 0. for v,t in rel.items()}
    assert len(pax)+len(x['cargo'])==len(rel)
    return engine,calibrated,historical,rel,dead

def simulate(i,rep,arm,cv=.2,reserve=0,limit=N,fast=False):
    engine,cal,hist,rel,dead=case(i)
    ref=plans[i,'frozen' if arm[0]=='A' else 'buffer']
    sim=Online.__new__(Online)
    sim.limit=limit;sim.counts=[];sim.memo={};sim.choices=[];sim.reserve=reserve
    policy={'1':'locked','2':'insertion','3':'resequence'}[arm[1]]
    sim.__init__(engine,rel,ref,policy,minimum_orders=4,turnaround=5.,
                 answer_deadlines=dead,admission='hold_50',plan_pool_size=1,scheduling='earliest',
                 traffic_field=LognormalTravelField(26121100+i,rep,cv,.5,30.),
                 commitment_diagnostics=True,wait_for_initial_pickup=True,
                 initial_times=hist if arm[0]=='A' else cal)
    def counted(*args,**kwargs):
        sim.used+=1
        return replay_suffix(*args,**kwargs)
    if fast:
        from accel import accelerate
        sim._active_options=accelerate(sim)
    else:
        ds.replay_suffix=counted
    try: events=sim.run()
    finally:ds.replay_suffix=replay_suffix
    au=audit_dynamic_log(engine,rel,events,len(ref),minimum_orders=4,turnaround=5.,
                    answer_deadlines=dead,allow_realized_time_violations=True)
    assert len(au['delivered'])==len(sim.service_promises)
    return dict(i=i,rep=rep,arm=arm,cv=cv,reserve=reserve,limit=limit,counts=sim.counts,
                choices=sim.choices,log=events,promises=sim.service_promises)
def run(job):
    i,j,cv,reserve,fast=job
    label=f'{i:03}_{j:02}_{round(cv*100)}_{reserve}'
    path=HERE/'raw'/(label+'.json.gz')
    if path.exists():return label+' cached'
    t=time.monotonic()
    rows=[simulate(i,j,a,cv,reserve,fast=fast) for a in
          (['A1','A2','A3','B1','B2','B3'] if not reserve else ['A2','A3','B2','B3'])]
    temp=path.with_suffix('.tmp')
    with gzip.open(temp,'wt',compresslevel=3) as f:json.dump(rows,f,separators=(',',':'),allow_nan=False)
    temp.replace(path)
    return (label,round(time.monotonic()-t,2),[len(z['choices']) for z in rows],sum(sum(z['counts']) for z in rows))
if __name__=='__main__':
    if 'test' in sys.argv:
        for x in scenes[:3]:print(run((x['scene'],0,.2,0,False)),flush=True)
    else:
        jobs=[(x['scene'],j,cv,r,True) for cv,r in [(.20,0),(0.,0),(.20,10)]
              for j in range(30 if cv else 1) for x in scenes]
        with Pool(4) as workers:
            for idx,result in enumerate(workers.imap_unordered(run,jobs)):
                print(idx,result,flush=True)
