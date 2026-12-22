"""Restricted exact cover on frozen candidate subroutes. No model calls."""
from common import *
from functools import lru_cache
from itertools import combinations,product
import time

BASE=P/'lock_b/baseline.json'
def inputs():
    check(sha(BASE)=='f622570cfc49dd621fb1e6aad314ebd00d3280a6c820de4a45cb3600a08dd975','contracts')
    check(sha(P/'protocol.md')=='515fc73c1a3ed24d84d975de4637fd8d715a7880088733766e92d632989c8ed3','protocol')
    ref=read(BASE)
    for s in sealed():
        r=ref[s.i]
        check(s.i==r['i'] and s.b['id']==r['scenario'] and s.original==r['original'],'scene')
        limits={int(k):v for k,v in r['limits'].items()}
        check(commitments(s,r['cargo'])==limits,'baseline')
        yield s,r,limits

def distance(e,r):
    return sum(e.distance[a][b] for a,b in zip((0,*r),(*r,0)))

def subroutes(s,r,limits,additional=()):
    # Removing matched service nodes cannot increase load or open request count
    # on the retained sequence. Check again for completeness.
    seen=set()
    bank={}
    for z in r['cargo']+s.b['extra']+list(additional):
        check(s.e.route(z) and ids(z)<=s.goods,'source route')
        cargo=sorted(ids(z)&limits.keys())
        for n in range(4,len(cargo)+1):
            for a in combinations(cargo,n):
                selected=set(a)
                path=tuple(x for x in z if (x-1)%50+1 in selected)
                if path in seen:continue
                seen.add(path)
                times=clock(s.e,path)
                if times is None or any(t>limits[k]+1e-8 for k,t in times.items()):continue
                check(s.e.route(path) is not None and times.keys()==selected,'path')
                m=mask(a)
                option=(distance(s.e,path),path)
                if m not in bank or option<bank[m]:bank[m]=option
    check(all(mask(ids(z)) in bank for z in r['cargo']),'lost pure baseline')
    return bank

def bits(m):
    while m:
        b=m&-m
        yield b
        m^=b

class Cover:
    def __init__(self,bank):
        self.bank=bank
        self.maxn=max((a.bit_count() for a in bank),default=0)
        index={}
        for a in bank:
            for b in bits(a):
                index.setdefault(b,[]).append(a)
        self.index=index
        self.calls=0
        self.solve=lru_cache(None)(self.exact)

    def exact(self,m,k):
        self.calls+=1
        n=m.bit_count()
        if k==0:
            return (0.,()) if not m else None
        if n<4*k or n>self.maxn*k:return None
        if k==1:
            if m not in self.bank:return None
            return self.bank[m][0],(m,)
        pivot=min(bits(m),key=lambda b:len(self.index.get(b,())))
        best=None
        lower=max(4,n-self.maxn*(k-1))
        upper=min(self.maxn,n-4*(k-1))
        for z in self.index.get(pivot,()):
            if z&m!=z or not lower<=z.bit_count()<=upper:continue
            remaining=m^z
            if k==2 and remaining not in self.bank:continue
            res=self.solve(remaining,k-1)
            if res is not None:
                val=(self.bank[z][0]+res[0],(z,)+res[1])
                if best is None or val<best:best=val
        return best

    def minimum(self,m,limit):
        if m==0:return (0,0.,())
        if not self.maxn:return None
        for k in range((m.bit_count()+self.maxn-1)//self.maxn,min(limit,m.bit_count()//4)+1):
            v=self.solve(m,k)
            if v is not None:
                return (k,v[0],tuple(self.bank[z][1] for z in v[1]))
        return None

def chains(s):
    windows=[interval(s.e,z) for z in s.original]
    k,prev=fleet(windows,5)
    groups={}
    for j in range(s.k):
        root=j
        while root in prev:
            root=prev[root]
        groups.setdefault(root,[]).append(j)
    check(k==len(groups),'chain count')
    return list(groups.values())

def passengers(s,limits,fixed,limit,groups=None):
    pure=tuple(map(tuple,s.original))
    source=groups or s.b['groups']
    options=[]
    for j,group in enumerate(source):
        valid=[]
        for x in group:
            r=tuple(x)
            added=ids(r)&s.goods
            if not added<=limits.keys():continue
            check(tuple(k for k in r if (k-1)%50+1 in s.pax)==pure[j],'order')
            check(s.e.route(r) is not None,'base feasibility')
            valid.append((mask(added),distance(s.e,r),j,r))
        check(any(z[-1]==pure[j] for z in valid),'outside option')
        options.append(valid)
    states={0:(0.,pure)}
    for chain in chains(s):
        possible={}
        for selection in product(*(options[j] for j in chain)):
            paths=list(pure)
            add=0
            dist=0.
            for m,d,j,r in selection:
                if add&m:break
                add|=m
                dist+=d
                paths[j]=r
            else:
                v=dist,tuple(paths)
                if add in possible and v>=possible[add]:continue
                if schedule(s,paths,limit,fixed,True):
                    possible[add]=v
        nxt={}
        for served,(d,paths) in states.items():
            for add,(more,change) in possible.items():
                if served&add:continue
                m=served|add
                if m in nxt and d+more>nxt[m][0]:continue
                q=list(paths)
                for j in chain:q[j]=change[j]
                cand=(d+more,tuple(q))
                if m not in nxt or cand<nxt[m]:
                    nxt[m]=cand
        states=nxt
    check(0 in states,'pure option')
    return states

def work(s,served):
    return sum(s.e.distance[o][o+50]*round(20*s.e.s['demand_cargo'][o-1]) for o in sorted(s.goods) if (1<<o)&served)

def choose(s,limits,states,cover,limit):
    target=mask(limits)
    win=None
    # Unlimited ties resolved deterministically by route sequence.
    for m in sorted(states,key=lambda m:(-m.bit_count(),-work(s,m),m)):
        d,paths=states[m]
        res=cover.minimum(target^m,limit if win is None else win[0])
        if res is None:continue
        k,cost,extras=res
        rank=(k,-m.bit_count(),-work(s,m),d+cost,paths,extras)
        if win is None or rank<win: win=rank
    check(win is not None,'no coverage')
    return win

def record(s,limits,mode,fixed,limit,paths,extra,states):
    times=schedule(s,paths,limit,fixed,True)
    check(times,'clock')
    freights=commitments(s,extra)
    on=set().union(*(ids(r)&s.goods for r in paths))
    check(not on&freights.keys() and on|freights.keys()==limits.keys(),'coverage')
    check(all(t<=limits[k]+1e-8 for k,t in freights.items()),'lateness')
    km0=sum(distance(s.e,r) for r in paths)
    km1=sum(distance(s.e,r) for r in extra)
    load=sum(timeline(s.e,r)[3] for r in paths)
    co=sum(timeline(s.e,r)[4] for r in paths)
    peaks=fleet([interval(s.e,z) for z in extra],5)[0] if extra else 0
    gaps=[]
    for j,r in enumerate(paths):
        for o,(p,t,a) in s.pure[j][0].items():
            pick=times[j][r.index(o)+1]
            drop=times[j][r.index(o+50)+1]
            gaps.extend([pick-p,drop-pick-3-t,drop-a])
    advance=max(0.,max(s.pure[j][6]*60-t[0] for j,t in enumerate(times)))
    return dict(i=s.i,mode=mode,fixed=int(fixed),limit=limit,sets=len(states),
        max_shared=max(m.bit_count() for m in states),served=len(limits),
        ontime=len(limits)-sum(t>1e-8 for t in freights.values()),late_min=sum(freights.values()),
        shared=len(on),extra=len(extra),orig_km=km0,extra_km=km1,km=km0+km1,
        work=work(s,mask(on)),util=100*load/(20*km0),co=100*co/(20*km0),peak=peaks,
        advance=advance,delay=max(0.,max(gaps)),original=paths,cargo=extra,times=times)

def process(s,r,limits):
    bank=subroutes(s,r,limits)
    c=Cover(bank)
    pure=tuple(map(tuple,s.original))
    empty={0:(sum(distance(s.e,z) for z in pure),pure)}
    rows=[record(s,limits,'raw',True,0,pure,r['cargo'],empty)]
    k,_,_,_,paths,extra=choose(s,limits,empty,c,len(r['cargo']))
    rows.append(record(s,limits,'separate',True,0,paths,extra,empty))
    for fixed in (True,False):
        for limit in (0,3,5,10):
            states=passengers(s,limits,fixed,limit)
            result=choose(s,limits,states,c,k)
            rows.append(record(s,limits,'shared',fixed,limit,*result[-2:],states))
    return rows,len(bank),c.calls

def run(out,lo,hi):
    results=[]
    with (out/'paths.jsonl').open('x') as f:
        for s,r,limits in inputs():
            if not lo<=s.i<hi:continue
            start=time.monotonic()
            rows,n,calls=process(s,r,limits)
            for v in rows:
                print(json.dumps(v,allow_nan=False,separators=(',',':')),file=f)
                results.append({k:x for k,x in v.items() if k not in ('original','cargo','times')})
            print(s.i,n,calls,round(time.monotonic()-start,2),[z['extra'] for z in rows],flush=True)
            f.flush()
            time.sleep(.12)
    table(out/'metrics.csv',results)

if __name__=='__main__':
    run(outdir(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
