"""For each matched route pair, partition the *same* cargo request IDs.
No changes to scheduling or scoring. Operates only on verified sources."""
from collections import defaultdict
import csv
import gzip
import json
import math
from statistics import fmean
import sys
from verify import ROOT,HERE,F,SIZES,Inputs,check,table,digest


def ids(data,n,record):
    best=record['best']
    points=[data['depot'],*data['loc']]
    windows=data['time_windows']
    passengers, delivered, punctual, mixed, together=set(),set(),set(),set(),set()
    at=0
    active=set()
    at_stop_or_moving=set()
    onboard=set()
    orders=set()
    passenger_route=False
    lateness={}
    for node in best['actions']:
        if node==2*n+1:
            check(at==0,'rejection while driving')
            continue
        distance=math.dist(points[node],points[at])*10
        if active:
            at_stop_or_moving.update(onboard)
            if distance>0:
                together.update(onboard)
        if at==0:
            t=max(10,windows[node-1][0]-distance/25)
        t+=distance/25
        at=node
        if node==0:
            check(not active and not onboard,'load at depot')
            if passenger_route:
                mixed.update(orders)
            orders.clear()
            passenger_route=False
            continue
        k=(node-1)%n+1
        if data['node_type'][k-1]:
            if node<=n:
                passenger_route=True
                active.add(k)
                passengers.add(k)
            else:
                active.remove(k)
        elif node<=n:
            onboard.add(k)
            orders.add(k)
        else:
            onboard.remove(k)
            delivered.add(k)
            late=max(0,t-windows[node-1][1])*60
            lateness[k]=late
            if not late:
                punctual.add(k)
        t=max(t,windows[node-1][0])+.05
    audit=best['audit']
    check(digest(best['actions'])==audit['plan_sha'],'trajectory')
    check((len(passengers),len(delivered),len(punctual),len(at_stop_or_moving))==
          tuple(audit[k] for k in ('passenger','cargo','ontime_cargo','co_count')),'counts',
          n,record['i'],record['method'],record['repeat'],len(passengers),len(delivered),
          len(punctual),len(together),audit)
    check(math.isclose(sum(lateness.values()),audit['cargo_late_min'],abs_tol=1e-7) and
          together<=mixed<=delivered,'partition')
    check(together<=at_stop_or_moving<=mixed,'co-loading')
    return passengers,delivered,punctual,mixed,together,lateness,at_stop_or_moving-together


def compare(a,b):
    pa,ca,oa,ma,ta,la,_=a
    pb,cb,ob,mb,tb,lb,_=b
    shared=ca&cb
    result=dict(pax_both=len(pa & pb),pax_drl_only=len(pa-pb),pax_other_only=len(pb-pa),
        cargo_both=len(shared),cargo_drl_only=len(ca-cb),cargo_other_only=len(cb-ca),
        both_punctual=len(oa&ob),only_drl_punctual_both=len((oa-ob)&shared),
        only_other_punctual_both=len((ob-oa)&shared),neither_punctual_both=len(shared-oa-ob),
        only_drl_punctual_unique=len(oa-cb),only_other_punctual_unique=len(ob-ca),
        delta_ontime_common=len(oa&shared)-len(ob&shared),delta_ontime_unique=len(oa-cb)-len(ob-ca),
        delta_late_min_common=sum(la[i]-lb[i] for i in sorted(shared)),
        delta_late_min_unique=sum(la[i] for i in sorted(ca-cb))-sum(lb[i] for i in sorted(cb-ca)),
        delta_mixed_count=len(ma)-len(mb),delta_together_count=len(ta)-len(tb),
        delta_ontime_mixed=len(oa&ma)-len(ob&mb),delta_ontime_pure=len(oa-ma)-len(ob-mb))
    check(result['delta_ontime_common']+result['delta_ontime_unique']==len(oa)-len(ob)
          ==result['delta_ontime_mixed']+result['delta_ontime_pure'],'cargo reconciliation')
    return result


def main(folder):
    inv=Inputs(folder/'inputs.json')
    paths={}
    for path in inv.lock:
        p=ROOT/path
        if p.parent.parent.name!='raw' or not p.parent.name.isdigit() or len(p.stem.split('_'))!=3:
            continue
        i,m,j=p.stem.split('_')
        key=int(p.parent.name),int(i),m,int(j)
        check(key not in paths,'duplicate')
        paths[key]=p
    with (folder/'cases.csv').open(encoding='utf-8-sig') as f:
        complete={(int(r['n']),int(r['i'])):r['scenario'] for r in csv.DictReader(f)}
    results=[]
    overlap=[]
    for n in SIZES:
        path=F/f'n{n}.jsonl.gz'
        inv.verify(path)
        with gzip.open(path,'rt') as f:
            for row in map(json.loads,f):
                i=row['i']
                if (n,i) not in complete:
                    continue
                check(complete[n,i]==row['scenario'],'case')
                def load(m,j):
                    record=inv.read(paths[n,i,m,j])
                    check(record['scenario']==row['scenario'],'sample')
                    item=ids(row['sample'],n,record)
                    overlap.append(dict(n=n,i=i,method=m,repeat=j,
                        mixed_orders=len(item[3]),positive_distance=len(item[4]),
                        legacy_count=record['best']['audit']['co_count'],
                        stationary_only=len(item[6]),order_ids=' '.join(map(str,sorted(item[6])))))
                    return item
                a=load('DRL',0)
                for m in ('GA','SA'):
                    values=[compare(a,load(m,j)) for j in range(5)]
                    means={k:fmean(r[k] for r in values) for k in values[0]}
                    results.append(dict(n=n,i=i,baseline=m,**means))
    summaries=[]
    for n in SIZES:
        for m in ('GA','SA'):
            rows=[q for q in results if q['n']==n and q['baseline']==m]
            if rows:
                summaries.append(dict(n=n,baseline=m,cases=len(rows),**{k:fmean(r[k] for r in rows) for k in means}))
    table(folder/'paired_orders.csv',results)
    table(folder/'orders_summary.csv',summaries)
    table(folder/'overlap.csv',overlap)
    print('complete scenarios',len(complete),'order comparisons',len(results)*5)


if __name__=='__main__':
    main(HERE/sys.argv[1])

