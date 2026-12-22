"""End-of-trip direct pickup-delivery witnesses. No schedule search or inference.
Each route is independent in the frozen planar benchmark. All times in hours.
"""
import math
import sys
import json
from collections import Counter
from dataio import Archive, verify_both, check, table, output, digest


def matching(options):
    """Maximum cardinality in this restricted graph, one extra order per route."""
    owner={}
    def augment(route,seen):
        for k in options[route]:
            if k in seen:
                continue
            seen.add(k)
            if k not in owner or augment(owner[k],seen):
                owner[k]=route
                return True
        return False
    for r in range(len(options)):
        augment(r,set())
    result={r:k for k,r in owner.items()}
    check(len(result)==len(owner),'duplicate')
    return result


def inspect(n,i,x,winner,profile):
    xy=[x['depot'],*x['loc']]
    windows=x['time_windows']
    def travel(a,b):
        return math.dist(xy[a],xy[b])*10/25

    seq=winner['actions']
    baseline,ref=verify_both(x,n,seq,profile)
    check(baseline==winner['audit'],'record mismatch')
    rejected=set(ref['rejected_ids'])
    pending=set(range(1,n+1))
    records=[]
    routes=[]
    options=[]
    t=at=0
    path=[]
    for step,a in enumerate(seq,1):
        if a==2*n+1:
            k=min(pending,key=lambda h:(windows[h-1][1],h))
            check(k in rejected and at==0,'reject')
            pending.remove(k)
            continue
        if a:
            if not at:
                depart=t=max(10,windows[a-1][0]-travel(0,a))
            t=max(windows[a-1][0],t+travel(at,a))+.05
            if a<=n:
                pending.remove(a)
            path.append(a)
            at=a
            continue
        check(len(path)>=8 and at>n,'invalid return')
        r=len(routes)
        routes.append(path)
        check(abs(ref['returns'][r]-(t+travel(at,0)))<1e-8,'clock')
        counts=Counter()
        feasible=[]
        extra=[]
        for k in sorted(pending):
            pick=max(t+travel(at,k),windows[k-1][0])
            if pick> windows[k-1][1]+1e-12:
                counts['pickup_closed']+=1
                continue
            drop_arr=pick+.05+travel(k,k+n)
            drop=max(drop_arr,windows[k+n-1][0])
            ride=drop-pick-.05
            pax=bool(x['node_type'][k-1])
            late=drop_arr>windows[k+n-1][1]
            if pax and (late or ride>min(70/60,travel(k,k+n)+.5)+1e-12):
                counts['pax_limit']+=1
                continue
            end=drop+.05+travel(k+n,0)
            if end>min(depart+3,16)+1e-12:
                counts['return_limit']+=1
                continue
            feasible.append(k)
            if not pax:
                counts['cargo']+=1
                if not late:
                    counts['on_time_cargo']+=1
            if k in rejected:
                counts['rejected']+=1
                if not pax and not late:
                    extra.append(k)
        check(sum(counts[f] for f in ('pickup_closed','return_limit','pax_limit'))+len(feasible)==len(pending),'reconcile')
        records.append(dict(n=n,i=i,trip=r,step=step,orders=len(path)//2,
            spare_min=60*(min(depart+3,16)-ref['returns'][r]),pending=len(pending),
            pickup_closed=counts['pickup_closed'],return_limit=counts['return_limit'],
            pax_limit=counts['pax_limit'],possible=len(feasible),cargo=counts['cargo'],
            punctual=counts['on_time_cargo'],eventually_rejected=counts['rejected'],
            addable_cargo=len(extra),possible_ids=' '.join(map(str,feasible)),
            addable_ids=' '.join(map(str,extra))))
        options.append(extra)
        path=[]
        at=0
    check(not path and not pending and len(routes)==baseline['trips'],'end')
    assignment=matching(options)
    # Move explicit rejections to the end. All original accepted nodes remain in the
    # same positions within each trip. Only the omitted, now-unserved IDs are rejected.
    if assignment:
        actions=[]
        for r,route in enumerate(routes):
            actions.extend(route)
            if r in assignment:
                k=assignment[r]
                actions.extend([k,k+n])
            actions.append(0)
        actions.extend([2*n+1]*(len(rejected)-len(assignment)))
        trial,verified=verify_both(x,n,actions,profile)
        check(set(verified['rejected_ids'])==rejected-set(assignment.values()),'rejection identity')
        check(ref['ride_minutes']==verified['ride_minutes'] and ref['departures']==verified['departures'],
              'passenger or departure changed')
        check(trial['total']==baseline['total']+len(assignment) and
              trial['ontime_cargo']==baseline['ontime_cargo']+len(assignment) and
              trial['trips']==baseline['trips'] and
              abs(trial['cargo_late_min']-baseline['cargo_late_min'])<1e-7,'damage')
        witness=dict(n=n,i=i,scenario=digest(x),plan_sha=baseline['plan_sha'],added_by_route=assignment,
                     actions=actions,audit=trial,delta_km=trial['km']-baseline['km'],
                     delta_energy=trial['energy']-baseline['energy'])
    else:
        witness=None
    return records,witness


def main(out):
    arc=Archive()
    details=[]
    summary=[]
    witnesses=[]
    for n in (100,200,25,50):
        profile=arc.config(n)['profile']
        for i,x in arc.scenarios(n):
            trips,trial=inspect(n,i,x,arc.winner(n,i),profile)
            details.extend(trips)
            if trial:
                witnesses.append(trial)
            summary.append(dict(n=n,i=i,trips=len(trips),cap_hit=int(len(trips)==(n+5)//6),
                n4=sum(t['orders']==4 for t in trips),has_pending=sum(t['pending']>0 for t in trips),
                possible=sum(t['possible']>0 for t in trips),
                possible4=sum(t['orders']==4 and t['possible']>0 for t in trips),
                any_rejected=sum(t['eventually_rejected']>0 for t in trips),
                addable_trips=sum(t['addable_cargo']>0 for t in trips),
                extra=len(trial['added_by_route']) if trial else 0,
                delta_km=trial['delta_km'] if trial else 0,
                delta_energy=trial['delta_energy'] if trial else 0))
        g=[row for row in summary if row['n']==n]
        print(n,len(g),sum(row['extra']>0 for row in g),{k:round(sum(row[k] for row in g),4)
              for k in g[0] if k not in ('i','n')},flush=True)
    table(out/'returns.csv',details)
    table(out/'cases.csv',summary)
    with (out/'witnesses.jsonl').open('x') as f:
        for item in witnesses:
            print(json.dumps(item,separators=(',',':')),file=f)


if __name__=='__main__':
    main(output(sys.argv[1]))

