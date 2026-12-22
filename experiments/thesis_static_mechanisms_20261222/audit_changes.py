"""Independent replay of each formal earlier-delivery witness, including exact service changes."""
import json, sys, math, struct, statistics
from collections import Counter
from dataio import D, rows, output, table, check, Archive, digest
from delay import clock
from model import evaluate, Scenario, legacy, score

def f32(x):
    return struct.unpack('f',struct.pack('f',x))[0]

def visits(x,n,seq):
    xy=[x['depot'],*x['loc']]
    tw=x['time_windows']
    stops={}
    route=0
    at=0
    for a in seq:
        if a==2*n+1:
            continue
        dt=math.dist(xy[at],xy[a])*10/25
        if a==0:
            route+=1
        else:
            if not at:
                t=max(10.,tw[a-1][0]-dt)
            start=max(t+dt,tw[a-1][0])
            stops[a]=(route,start)
            t=start+.05
        at=a
    return stops

def main(out):
    arc=Archive()
    base_dir=D/'drop_a'
    witnesses={(v['n'],v['i']):v for v in map(json.loads,(base_dir/'witnesses.jsonl').open()) if v['source']=='formal'}
    result=[]
    for n in [25,50,100,200]:
        p=arc.config(n)['profile']
        spec=Scenario(n,(n+5)//6)
        tie=Scenario(n,(n+5)//6,tie='ontime')
        for i,x in arc.scenarios(n):
            if (n,i) not in witnesses:
                continue
            v=witnesses.pop((n,i))
            ref=arc.winner(n,i)
            seq=ref['actions']
            after=v['actions']
            check(digest(x)==v['sample'] and digest(seq)==v['original'],'identity')
            test=seq[:]
            for e in v['events']:
                k=test.pop(e['step_before']-1)
                check(k==n+e['order'] and not x['node_type'][k-1],'moved node')
                test.insert(e['step_after']-1,k)
            check(test==after,'reproduce')
            before_times=visits(x,n,seq)
            after_times=visits(x,n,after)
            check(before_times.keys()==after_times.keys(),'set')
            later=[]
            for a,(r,t) in before_times.items():
                route,when=after_times[a]
                check(r==route,'route')
                if x['node_type'][a-1]:
                    check(t==when,'passenger')
                elif a>n:
                    cut=x['time_windows'][a-1][1]
                    check(max(0,when-cut)<=max(0,t-cut),'cargo')
                    if when>t+1e-10:
                        later.append((when-t)*60)
            u,b=evaluate(x,seq,spec),evaluate(x,after,spec)
            check(u['cargo_ontime']+sum(e['gain'] for e in v['events'])==b['cargo_ontime'],'delta')
            prior,new=legacy(u,p),legacy(b,p)
            check(abs(prior-ref['audit']['objective'])<1e-7 and abs(new-v['audit']['objective'])<1e-7,'score')
            result.append(dict(n=n,i=i,gain=b['cargo_ontime']-u['cargo_ontime'],later_ontime=len(later),
                max_change=max(later,default=0),delta_old=prior-new,old_f32_tie=int(f32(prior)==f32(new)),
                delta_physical=score(u,spec)-score(b,spec),delta_ontime=score(u,tie)-score(b,tie)))
    check(not witnesses,'coverage')
    table(out/'results.csv',result)
    for n in [50,100,200]:
        group=[r for r in result if r['n']==n]
        values=[r['delta_old'] for r in group]
        print(n,len(group),sum(v>0 for v in values),min(values),statistics.median(values),
            sum(r['old_f32_tie'] for r in group),sum(r['later_ontime'] for r in group),
            sum(r['later_ontime']>0 for r in group),max(r['max_change'] for r in group))

if __name__=='__main__':
    main(output(sys.argv[1]))
