"""Decompose run costs before averaging. Count trade-offs with no imputation."""
from increment import *
from model import cargo_fee
from statistics import mean
from collections import defaultdict

def summarize(folder):
    inventory=Inputs(folder/'inputs.json')
    profiles={int(n):inventory.read(ROOT/p)['profile'] for n,p in inventory.read(F/'index.json')['config'].items()}
    fields=['total','pax','cargo','ontime_cargo','trips','cargo_late_min','J','reject','energy_score','trip_score','cargo_score','secondary']
    items=defaultdict(list)
    for r in rows(folder/'runs.csv'):
        n,i=int(r['n']),int(r['i'])
        v={k:float(r[k]) for k in fields[:7]}
        p=profiles[n]
        v.update(reject=(n-v['total'])*575,energy_score=float(r['energy'])/p['energy_cost_raw'],
            trip_score=60*v['trips']/p['vehicle_cost_norm'],
            cargo_score=2.5*cargo_fee(v['cargo_late_min'])/p['cargo_delay_cost_raw'])
        v['secondary']=v['J']-v['reject']
        check(abs(v['secondary']-v['energy_score']-v['trip_score']-v['cargo_score'])<1e-7,'objective',n,i)
        items[n,i,r['method']].append(v)
    details=[]
    counts=[]
    for n in SIZES:
        for m in ['GA','SA']:
            group=[]
            for i in range(200):
                if any(len(items[n,i,b])!=REPS[b] for b in REPS):continue
                delta={k:items[n,i,'DRL'][0][k]-mean(r[k] for r in items[n,i,m]) for k in fields}
                t=dict(n=n,i=i,baseline=m,**delta)
                group.append(t)
                details.append(t)
            def less(r):return r['ontime_cargo']< -1e-7
            def more(r):return r['total']>1e-7
            def fewer(r):return r['trips']< -1e-7
            counts.append(dict(n=n,baseline=m,complete=len(group),unobserved=200-len(group),
                **{k:mean(r[k] for r in group) for k in fields},
                lower_J=sum(r['J']< -1e-7 for r in group),
                worse_secondary=sum(r['secondary']>1e-7 for r in group),
                more_total=sum(more(r) for r in group),fewer_timely=sum(less(r) for r in group),
                more_total_fewer_timely=sum(more(r) and less(r) for r in group),
                more_total_fewer_timely_fewer_trips=sum(more(r) and less(r) and fewer(r) for r in group),
                more_total_fewer_timely_fewer_trips_more_late=sum(more(r) and less(r) and fewer(r) and r['cargo_late_min']>1.e-7 for r in group)))
    for r in rows(folder/'comparison.csv'):
        if r['cohort']=='main' and r['field'] in fields:
            a,=[a for a in counts if a['n']==int(r['n']) and a['baseline']==r['baseline']]
            check(abs(a[r['field']]-float(r['drl_minus_baseline']))<1.e-7,'difference')
    table(folder/'tradeoff_cases.csv',details)
    table(folder/'tradeoff.csv',counts)
if __name__=='__main__':summarize(HERE/sys.argv[1])
