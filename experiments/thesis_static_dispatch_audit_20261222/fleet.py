"""Simultaneous vehicle needs under given trip start/finish times.
Fixed same depot, homogeneous vehicles, intervals include layover at destination."""
from gates import *
from statistics import fmean

def interval(e,r):
    u=0
    for a in r:
        dt=e.distance[u][a]/25
        if not u:
            start=t=max(10,e.s['time_windows'][a-1][0]-dt)
        t=max(t+dt,e.s['time_windows'][a-1][0])+.05
        u=a
    return start*60,(t+e.distance[u][0]/25)*60

def fleet(times,pad):
    # Assign earliest free vehicle and verify by independent overlap depth.
    vehicles=[]
    prev={}
    for j,(start,end) in sorted(enumerate(times),key=lambda r:(r[1][0],r[0])):
        if not vehicles or min(vehicles)[0]>start:
            vehicles.append((end+pad,len(vehicles),j))
        else:
            _,v,i=min(vehicles)
            prev[j]=i
            vehicles[v]=(end+pad,v,j)
    peak=max(sum(l<=t<h+pad for l,h in times) for t,_ in times)
    check(len(vehicles)==peak,'vehicle count')
    return peak,prev

def diagnose(s,rs,pad):
    ref=[interval(s.e,r) for r in s.original]
    trips=[interval(s.e,r) for r in rs]
    shared=trips[:s.k]
    base,connections=fleet(ref,pad)
    overlap=sum(shared[i][1]+pad>shared[j][0] for j,i in connections.items())
    needs=fleet(shared,pad)[0]
    all_trips=fleet(trips,pad)[0]
    return dict(base=base,only_original=needs,all_vehicles=all_trips,links=len(connections),
        breaks=overlap,more_for_original=int(needs>base),more_overall=int(all_trips>base),
        changed_start=sum(abs(a[0]-b[0])>.006 for a,b in zip(ref,shared)),
        early_start=sum(a[0]-b[0]>.006 for a,b in zip(ref,shared)),
        earliest_shift=max(a[0]-b[0] for a,b in zip(ref,shared)),
        later_finish=sum(b[1]-a[1]>.006 for a,b in zip(ref,shared)),
        latest_shift=max(b[1]-a[1] for a,b in zip(ref,shared)),
        max_duration=max(e-t for t,e in trips))

def main(out):
    data={j:read(L/f'result_{j}.json') for j in SEEDS}
    records=[]
    for i,b,e in load():
        s=Case(i,b,e)
        for pad in [0,5,10]:
            ref=diagnose(s,s.ref,pad)
            for j in SEEDS:
                for m,r in data[j][i].items():
                    z=diagnose(s,r['routes'],pad)
                    delta=z['all_vehicles']-ref['all_vehicles']
                    records.append(dict(i=i,seed=j,method=m,pad=pad,added=r['added'],saved=s.K-r['added'],
                        delta_fleet=delta,fewer=int(delta<0),more=int(delta>0),link_failed=int(z['breaks']>0),
                        any_advance=int(z['early_start']>0),**z))
    table(out/'records.csv',records)
    totals=[]
    for pad,m in sorted({(r['pad'],r['method']) for r in records}):
        group=[r for r in records if r['pad']==pad and r['method']==m]
        v={k:fmean(r[k] for r in group) for k in group[0] if k not in ('pad','method','i','seed')}
        totals.append(dict(pad=pad,method=m,**v))
        if pad==5:
            print(m,*[round(v[k],4) for k in ('base','only_original','all_vehicles','link_failed','more_for_original','fewer','more','any_advance')])
    table(out/'summary.csv',totals)

if __name__=='__main__':
    main(folder(sys.argv[1]))
