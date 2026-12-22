"""Simulate all four cells from scratch. Run from repository root with Python -B."""
from pathlib import Path
import copy,csv,gzip,sys,json,time,hashlib
from multiprocessing import Pool
H=Path(__file__).resolve().parent
OLD=H.parent/'fleet_chain_20261219'
SUP=H.parent/'trip_supply_20261213'
sys.path.insert(0,str(OLD))
import chain as c
from accel import accelerate
import crosscheck as ck
sim=c.sim
plans={x['scene']:x for x in json.loads((SUP/'alternatives.json').read_text()) if x['main'] and x['delta']==5}
assert set(plans)==set(c.plan)
def derive(i):
    z=plans[i]
    km,h,m,w,p,f,flow,tar,dep,ref=ck.inputs(i,'B')
    ids=[k for k in range(len(ref)) if k!=z['remove']]
    rs=z['routes']
    drop=set(z['unserved'])
    assert {v for line in rs for v in line if v<=50}==set(tar)-drop
    assert len(rs)==len(ids)
    planned=[];finish=[]
    for k,line in zip(ids,rs):
        assert len(line)>=8 and line[0]==ref[k][0] and [v for v in line if v in ref[k]]==ref[k]
        t=dep[k];u=0;planned.append(float(t))
        for v in line:
            t=max(w[v,0],t+m[u,v])
            if v<=50:
                t=max(t,tar[v]);assert t<=min(w[v,1],tar[v]+5)+.006001
            t+=3;u=v
        finish.append(float(t+m[u,0]));assert finish[-1]<=min(360,planned[-1]+180)+.006001
    main=c.plan[i];K=main['fleet']
    def bind(d,r):
        n=len(d);slots=[0.]*K;chains=[[] for _ in slots];unit=[-1]*n;prev=[-1]*n;limits=[None]*n
        for k in sorted(range(n),key=lambda j:(d[j],j)):
            v=slots.index(min(slots));assert slots[v]<=d[k]+1.e-7
            if chains[v]:
                prev[k]=last=chains[v][-1];limits[last]=d[k]
            slots[v]=r[k]+5;chains[v].append(k);unit[k]=v
        return dict(unit=unit,prev=prev,planned=d,finish=r,chains=chains,limits=limits,fleet=K)
    assert bind(main['planned'],main['finish'])==main
    small=bind(planned,finish)
    return dict(ids=ids,drop=sorted(drop),full=main,less=small)
P={i:derive(i) for i in sorted(plans)}
def reduced(i,j,freight,fast):
    z=plans[i];ids=P[i]['ids'];duty=P[i]['less'];drop=set(P[i]['drop'])
    engine,cal,_,rel0,dead0=sim.case(i)
    _,_,_,w,_,_,_,tar,_,_=ck.inputs(i,'B')
    target={v:t for v,t in tar.items() if v not in drop}
    rel={v:t for v,t in rel0.items() if v not in drop};dead={v:dead0[v] for v in rel}
    engine.s=copy.copy(engine.s)
    tw=engine.s['time_windows']=[list(x) for x in engine.s['time_windows']]
    for v,t in target.items():tw[v-1][0]=max(tw[v-1][0],10+t/60)
    if hasattr(engine,'_flat_times'):del engine._flat_times
    class SameField(sim.LognormalTravelField):
        def draw(self,nominal,departure,source,goal,vehicle,trip,index):
            return super().draw(nominal,departure,source,goal,ids[vehicle],ids[trip],index)
    model=c.DutySimulator.__new__(c.DutySimulator)
    # Original pickup notifications are already imposed above. Never reset to the replacement schedule.
    model.floor_set=True
    model.lead=0;model.duty=duty;model.guard=freight
    model.limit=1500;model.counts=[];model.memo={};model.choices=[];model.reserve=20 if freight else 0
    model.__init__(engine,rel,z['routes'],'resequence' if freight else 'locked',
       minimum_orders=4,turnaround=5.,answer_deadlines=dead,admission='hold_50',
       plan_pool_size=1,scheduling='earliest',traffic_field=SameField(26121100+i,j,.2,.5,30.),
       commitment_diagnostics=True,wait_for_initial_pickup=True,initial_times=cal)
    for v,t in target.items():
        assert abs(model.sample['time_windows'][v-1][0]-max(10+w[v,0]/60,10+t/60))<1e-6
        a=model.service_promises[v]['pickup_start']
        assert t-1.e-5<=a<=min(w[v,1],t+5)+.00601
        model.service_promises[v]['pickup_start']=t
    def counted(*args,**kw):
        model.used+=1
        return sim.replay_suffix(*args,**kw)
    if fast:model._active_options=accelerate(model)
    else:sim.ds.replay_suffix=counted
    try: log=model.run()
    finally:sim.ds.replay_suffix=sim.replay_suffix
    au=sim.audit_dynamic_log(engine,rel,log,len(ids),minimum_orders=4,turnaround=5.,answer_deadlines=dead,allow_realized_time_violations=True)
    assert len(au['delivered'])==len(model.service_promises)
    return json.loads(json.dumps(dict(i=i,rep=j,arm='B3' if freight else 'B1',cv=.2,reserve=model.reserve,lead=0,limit=1500,counts=model.counts,choices=model.choices,log=log,promises=model.service_promises,guard=freight,prev=duty['prev'],unit=duty['unit'])))
def run(i,j,fast=True):
    rows=[c.run_one(i,j,'B1',0,False,fast),c.run_one(i,j,'B3',20,True,fast),reduced(i,j,False,fast),reduced(i,j,True,fast)]
    with gzip.open(OLD/'raw'/f'{i:03}_{j:02}.json.gz') as fp:
        orig=json.load(fp)
        for k,l in [(0,0),(1,4)]:assert rows[k]==orig[l],(i,j,k,'old diverged')
    for label,x in zip('ABCD',rows):
        small=label in 'CD';plan=P[i]['less' if small else 'full']
        x.update(label=label,ids=P[i]['ids'] if small else list(range(len(x['unit']))),fleet=plan['fleet'])
        d,r=[{e['trip']:e['time'] for e in x['log'] if e['event']==ev}for ev in ('trip_start','return')]
        assert len(d)==len(r)==len(x['unit'])
        for k,t in enumerate(plan['planned']):
            u=plan['prev'][k]
            assert abs(d[k]-max(t,r[u]+5 if u!=-1 else 0))<1e-6
    return rows
def work(key):
    i,j=key;path=H/'raw'/f'{i:03}_{j:02}.json.gz'
    if path.exists():
        with gzip.open(path)as fp: assert [(v['i'],v['rep'],v['label']) for v in json.load(fp)]==[(i,j,v)for v in 'ABCD']
        return 0
    rows=run(i,j)
    temp=path.with_suffix('.partial')
    with gzip.open(temp,'wt',compresslevel=5)as fp:json.dump(rows,fp,separators=(',',':'),allow_nan=False)
    temp.replace(path)
    return 1
if __name__=='__main__':
    print('scenario cap sum',sum(t['full']['fleet'] for t in P.values()))
    for v in ['full','less']:
        print(v,'trips, used, connections',sum(len(t[v]['unit']) for t in P.values()),sum(len(set(t[v]['unit']))for t in P.values()),{i:t[v]['prev'] for i,t in P.items()if max(t[v]['prev'])>=0})
    if 'test' in sys.argv:
        (H/'plans.json').write_text(json.dumps(P,indent=2))
        import check_supply
        for i,j in [(33,0),(77,0),(41,5),(17,0),(26,4),(93,0),(6,3)]:
            rows=run(i,j)
            assert rows==run(i,j,False)
            for x in rows:check_supply.audit(x)
            print(i,j,'fast=reference')
    else:
        assert json.loads((H/'plans.json').read_text())=={str(i):p for i,p in P.items()}
        (H/'raw').mkdir(exist_ok=True)
        jobs=[(i,j)for i in [77]+[i for i in P if i!=77]for j in range(30)]
        started=time.monotonic();n=0
        with Pool(4)as pool:
            for k,flag in enumerate(pool.imap_unordered(work,jobs),1):
                n+=flag
                if k%60==0 or k==1: print(k,n,'new paired files',round(time.monotonic()-started,2),flush=True)
