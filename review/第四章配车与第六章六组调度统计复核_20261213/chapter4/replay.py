"""Chapter 4. Fixed timetable and freight commitments, in minutes after 10:00."""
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
def assess(scene,d,key,ref):
    routes=d['routes'][key];n=len(ref)
    factorial=key.isdigit()
    change=factorial and key[-1]=='1'
    assert n<=len(routes)<=9 and (len(routes)==n or factorial and key[1]=='1')
    fixed=key.endswith(('both','start'))
    q=[];seen=set();delay=[];ride=[]
    for k,r in enumerate(routes):
        assert not seen.intersection(r);seen.update(r)
        b=ref[k] if k<n else None
        z=route(d,r,b['dep'] if fixed else None)
        if b:
            assert b['pax'].keys()==z['pax'].keys()
            assert change or [v for v in r if d['p'][v-1]]==d['routes']['ref'][k]
            if key.endswith('both'):assert z['ret']<=b['ret']+tol
            for j,(h,m) in z['pax'].items():
                h0,m0=b['pax'][j]
                delay.append(max(0,h-h0));ride.append(max(0,m-m0))
        else:assert not z['pax']
        q.append(z)
    assert max(delay)<= (int(key[0]) if not factorial and key!='ref' else 5)+tol
    if not factorial and key!='ref':assert max(ride)<=int(key[0])+tol
    m,slots=fleet(q)
    old,new=q[:n],q[n:]
    def total(k,rr):return sum(x[k] for x in rr)
    def deliveries(rr):return sum(len(x['freight']) for x in rr)
    def good(rr):return sum(sum(x['freight'].values()) for x in rr)
    early=[x['dep']<b['dep']-tol for x,b in zip(q,ref)]
    late=[x['ret']>b['ret']+tol for x,b in zip(q,ref)]
    row=dict(scene=scene,key=key,passengers=len(delay),orig=n,add=len(new),old=deliveries(old),
             new=deliveries(new),oldok=good(old),newok=good(new),ok=good(q),cargo=deliveries(q),
             oldkm=total('km',old),newkm=total('km',new),km=total('km',q),overkm=total('overkm',old),
             shared=sum(len(x['shared']) for x in old),early=sum(early),late=sum(late),
             wait=fmean(delay),wait90=pct(delay,.9),ride=fmean(ride),ride90=pct(ride,.9),
             ref=fleet(ref)[0],fleet=m,oldfleet=fleet(old)[0],fleet0=fleet(q,0)[0],fleet10=fleet(q,10)[0])
    detail=[]
    for j,x in enumerate(q):
        detail.append(dict(scene=scene,key=key,trip=j+1,vehicle=slots[j],new=int(j>=n),dep=x['dep'],ret=x['ret'],
             km=x['km'],orders=len(x['freight']),ok=sum(x['freight'].values()),shared=len(x['shared']),
             freight=' '.join(str(v) for v in sorted(x['freight'])),timely=' '.join(str(v) for v in sorted(x['freight']) if x['freight'][v])))
    return row,detail
def collect():
    data=json.loads(gzip.decompress((base/'data.json.gz').read_bytes()))
    rows=[];details=[]
    for i,d in data.items():
        d['a']={(u,v):(km,mins) for u,v,km,mins in d['arc']}
        ref=[route(d,r) for r in d['routes']['ref']]
        assert all(not x['freight'] for x in ref)
        for key in d['routes']:
            row,detail=assess(int(i),d,key,ref)
            rows.append(row);details.extend(detail)
    assert len(rows)==1504
    return rows,details
def save(name,rr):
    with (base/name).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
if __name__=='__main__':
    rows,details=collect()
    if '--export' in sys.argv:
        save('scenes.csv',rows);save('trips.csv',details)
    for z in ['ref','000','001','010','011','0free','0start','0both','5free','5start','5both']:
        sub=[x for x in rows if x['key']==z]
        print(z,{k:sum(x[k] for x in sub) for k in 'orig add old new oldok newok fleet oldfleet fleet0 fleet10 shared early late'.split()})
