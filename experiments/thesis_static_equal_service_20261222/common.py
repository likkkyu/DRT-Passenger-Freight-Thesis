"""Read only the sealed reservation benchmark. All times below are in minutes."""
from pathlib import Path
import sys
P=Path(__file__).resolve().parent
OLD=P.parent/'thesis_static_dispatch_audit_20261222'
sys.path.insert(0,str(OLD))
from retime import Case, schedule, fleet, interval, timeline, load, L, E, LAB, ROOT, SEEDS, RouteEngine, best_insertion
from archive import check, sha, table, write, read, Scenario, evaluate
from model import Invalid
import csv,json,math

def outdir(tag):
    p=P/tag
    check(p.parent==P and not p.exists(),'use new output name')
    p.mkdir()
    return p

def sealed():
    for line in (OLD/'SHA256SUMS').read_text().splitlines():
        h,p=line.split('  ',1)
        check(sha(OLD/p)==h,'source changed',p)
    for i,b,e in load():
        s=Case(i,b,e)
        check(all(not (set(r)&s.goods) for r in s.original),'pure')
        check(schedule(s,s.original,0,True,True),'pure chain')
        yield s

def ids(r):
    return frozenset(k for k in r if k<=50)

def mask(keys):
    return sum(1<<k for k in keys)

def clock(e,r):
    # Earliest service schedule for a cargo-only extra trip under the old convention.
    at=0
    late={}
    for a in r:
        dt=e.distance[at][a]*2.4
        lo,hi=e.s['time_windows'][a-1]
        if not at:
            depart=t=max(600.,lo*60-dt)
        start=max(lo*60,t+dt)
        if a<=50:
            if start>hi*60+1e-8:return None
        else:
            late[a-50]=max(0.,start-60*hi)
        t=start+3.
        at=a
    end=t+e.distance[at][0]*2.4
    if end>min(depart+180.,960.)+1e-8:return None
    return late

def commitments(s,routes):
    out={}
    for r in routes:
        l=clock(s.e,r)
        check(l is not None and not out.keys()&l.keys(),'commitment',s.i)
        out.update(l)
    return out

class StrictCargo(RouteEngine):
    def _route(self,nodes):
        v=super()._route(nodes)
        if v and nodes and clock(self,nodes) is None:
            return None
        return v

def independent(s,strict=False):
    # Same as static_lab.guard.build on the entire pickup-deadline cargo order.
    engine=StrictCargo if strict else RouteEngine
    e=engine(s.e.s,s.e.c,s.e.profile,vehicles=9-s.k)
    cargo=sorted(s.goods,key=lambda k:(e.s['time_windows'][k-1][1],k))
    check(cargo==s.b['goods'],'priority')
    routes=[]
    for o in cargo:
        trial=best_insertion(e,routes,o)
        if trial is not None:routes=trial
    while any(len(r)<8 for r in routes):
        j=min((j for j,r in enumerate(routes) if len(r)<8),key=lambda j:(len(routes[j]),j))
        for o in routes.pop(j):
            if o<=50:
                trial=best_insertion(e,routes,o,existing_only=True)
                if trial is not None: routes=trial
    if not strict:
        check(all(list(r) in s.b['extra'] for r in routes),'missing frozen reference',s.i)
    return routes

def freeze(out):
    base=[]
    samples=[]
    for s in sealed():
        old=independent(s)
        routes=independent(s,True)
        if old!=routes:
            print('strict change',s.i,flush=True)
        limits=commitments(s,routes)
        physical=evaluate(s.e.s,s.e.actions(s.original+routes),Scenario(50,9),s.pax)
        check(physical['cargo']==len(limits) and physical['cargo_ontime']==sum(v<1e-8 for v in limits.values()),'count')
        base.append(dict(i=s.i,scenario=s.b['id'],original=s.original,cargo=routes,limits=limits,raw=old))
        samples.append(dict(i=s.i,demand=len(s.goods),served=len(limits),punctual=physical['cargo_ontime'],
            cargo_trips=len(routes),original=s.k,pax=len(s.pax),old_count=len(s.must),
            new_only=len(limits.keys()-s.must),old_only=len(s.must-limits.keys()),old_punctual=len(s.due)))
    write(out/'baseline.json',base)
    table(out/'baseline.csv',samples)
    print(len(samples),{k:sum(r[k] for r in samples) for k in samples[0] if k!='i'})
    print('different commitments',sum(r['old_only']+r['new_only']>0 for r in samples))
    print(sha(out/'baseline.json'))

if __name__=='__main__':
    freeze(outdir(sys.argv[1]))
