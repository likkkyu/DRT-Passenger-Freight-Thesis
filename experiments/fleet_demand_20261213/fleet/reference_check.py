"""Independent replay adapted from the Appendix H checker. Minutes after 10:00."""
from pathlib import Path
from statistics import fmean
from collections import Counter
from itertools import combinations
import heapq, json, gzip, sys, csv
if not __debug__:raise RuntimeError('需要启用断言')
base=Path(__file__).resolve().parent
tol=.006
def pct(x,q):
    t=sorted(x);v=q*(len(x)-1);k=int(v)
    return t[k]+(v-k)*(t[min(k+1,len(t)-1)]-t[k])
def fleet(q,turn=5):
    # Independent lower bound from concurrent occupied vehicles.
    peak=max(sum(v['dep']<=u['dep']<v['ret']+turn for v in q) for u in q)
    h=[];slots={}
    for j,t in sorted(enumerate(q),key=lambda x:x[1]['dep']):
        if h and h[0][0]<=t['dep']:_,slot=heapq.heappop(h)
        else:slot=len(h)+1
        slots[j]=slot
        heapq.heappush(h,(t['ret']+turn,slot))
    assert len(h)==peak
    for i,j in combinations(range(len(q)),2):
        if slots[i]==slots[j]:
            assert q[i]['dep']>=q[j]['ret']+turn or q[j]['dep']>=q[i]['ret']+turn
    return peak,slots
def route(d,r,fixed=None):
    assert len(set(r))==len(r)>=8
    a=d['a'];p=d['p'];f=d['f'];w=d['w']
    start=max(0,w[r[0]-1][0]-a[0,r[0]][1]) if fixed is None else fixed
    t=start;u=0;km=overkm=0;live={};pax={};freight={};shared=set()
    for v in r:
        dx,dt=a[u,v];km+=dx
        if dx>0 and any(p[j-1] for j in live) and any(f[j-1] for j in live):
            overkm+=dx;shared.update(j for j in live if f[j-1])
        arrive=t+dt
        l,h=w[v-1];b=max(arrive,l)
        if v<=50:
            assert b<=h+tol and v not in live
            live[v]=b
        else:
            j=v-50;at=live.pop(j);ride=b-at-3
            if p[j-1]:
                assert ride<=min(70,a[j,v][1]+30)+tol
                pax[j]=(at,ride)
            else:freight[j]=arrive<=h+tol
        assert len(live)<=6 and sum(p[j-1] for j in live)<=15 and sum(f[j-1] for j in live)<=20
        t=b+3;u=v
    assert not live
    t+=a[u,0][1];km+=a[u,0][0]
    assert t<=min(360,start+180)+tol
    return dict(dep=start,ret=t,km=km,overkm=overkm,pax=pax,freight=freight,shared=shared)
