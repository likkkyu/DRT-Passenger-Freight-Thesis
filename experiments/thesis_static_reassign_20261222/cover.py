"""Check exact cover by independent passenger-route insertions. No solving external jobs."""
from locked import *
from typing import NamedTuple
class Cost(NamedTuple):
    km:float
    e:float
    edit:tuple
def add(pool,z):
    if any(a.km<=z.km and a.e<=z.e for a in pool):return
    pool[:]=[a for a in pool if a.km<z.km or a.e<z.e]
    pool.append(z)

def fit(r,seq,origins,mode):
    x,n=r.x,r.n
    d=r.d
    f=h=load=0;prev=0;t=r.dep;kwh=km=0
    for a in seq:
        leg=d(prev,a);km+=leg*25;kwh+=leg*25*.18*(1+(65*h+f)/10000)
        lo,hi=x['time_windows'][a-1]
        b=max(lo,t+leg)
        if a in r.t:
            if abs(b-r.t[a])>EPS:return
        else:
            if mode.startswith('empty') and h:return
            origin=origins[a-n if a>n else a]
            if a<=n and b>hi+EPS:return
            if (mode.endswith('early') or mode.endswith('pick' if a<=n else 'drop')) and b>origin.t[a]+EPS:return
            if a>n and b>max(hi,origin.t[a])+EPS:return
            if a>n and origin.l[a]==0 and b>hi:return
        load+=1 if a<=n else -1;f+=round(x['demand_cargo'][a-1]*20)
        h+=round(x['demand_passenger'][a-1]*15)
        if load>6 or f>20 or h>15:return
        t=b+.05;prev=a
    back=d(prev,0)
    if t+back>r.ret+EPS:return
    return (km+back*25-r.km,kwh+back*25*.18-r.e)

def possibilities(j,r,ks,edges,origins,mode,counts):
    # Insert pairs in fixed identity order. A final order has a unique deletion history.
    vals=collections.defaultdict(list)
    positions={k:set((a,b)for a,b,*_ in edges[k][j])for k in ks if j in edges[k]}
    def rec(todo,seq,mask):
        for i,k in enumerate(todo):
            if k not in positions:continue
            ind=collections.defaultdict(list);idx=0
            for h,u in enumerate(seq):
                ind[idx].append(h)
                idx+=u in r.t
            for a,b in sorted(positions[k]):
                for s in ind[a]:
                    for t in ind[b]:
                        if t<s:continue
                        q=seq[:s]+(k,)+seq[s:t]+(k+r.n,)+seq[t:]
                        counts['tested']+=1
                        price=fit(r,q,origins,mode)
                        if price is not None:
                            counts['valid']+=1
                            m=mask|(1<<ks.index(k))
                            add(vals[m],Cost(*price,((j,q),)))
                            rec(todo[i+1:],q,m)
    rec(ks,r.r,0)
    return vals

def solve(rs,donors,edges,mode,counts):
    origins={a-rs[j].n:rs[j]for j in donors for a in rs[j].l}
    ks=sorted(origins,key=lambda k:(len(edges[k]),k))
    hosts=sorted(set().union(*(edges[k].keys() for k in ks)))
    options=[]
    for j in hosts:
        vals=possibilities(j,rs[j],ks,edges,origins,mode,counts)
        if vals:options.append(vals)
    # Covered identity set is the sufficient state. Retain all non-dominated km/kWh costs.
    allmask=(1<<len(ks))-1
    suffix=[0]*(len(options)+1)
    for j in reversed(range(len(options))):
        suffix[j]=suffix[j+1]
        for q in options[j]:suffix[j]|=q
    old={0:[Cost(-sum(rs[j].km for j in donors),-sum(rs[j].e for j in donors),())]}
    for j,vals in enumerate(options):
        nxt=collections.defaultdict(list)
        for mask,costs in old.items():
            if mask|suffix[j+1]==allmask:
                for v in costs:add(nxt[mask],v)
            for q,extra in vals.items():
                if q&mask or q|mask|suffix[j+1]!=allmask:continue
                for c in costs:
                    for v in extra:add(nxt[q|mask],Cost(c.km+v.km,c.e+v.e,c.edit+v.edit))
        old=nxt
        if not old:break
    return sorted(old.get(allmask,[]))

def edges_for(n,rs,donors,mode):
    edges={}
    for j in donors:
        for a in rs[j].l:
            k=a-n;edges[k]={}
            for i,r in enumerate(rs):
                if not r.mixed:continue
                v=[o for o in r.insert(k)if qualify(rs[j],k,o,mode)]
                if v:edges[k][i]=v
            assert edges[k]
    return edges

def build(rs,removed,edit,actions):
    n=rs[0].n
    # The vehicle sequence has no interleaving timing semantics. Encode all unserved IDs at the end.
    return [a for i,r in enumerate(rs) if i not in removed for a in (*edit.get(i,r.r),0)]+[2*n+1]*actions.count(2*n+1)

def evidence(rs,donors,cost,mode,b,profile):
    change=dict(cost.edit);seq=build(rs,donors,change,b['actions'])
    n=rs[0].n;x=rs[0].x
    base,old=verify_both(x,n,b['actions'],profile)
    after,new=verify_both(x,n,seq,profile)
    assert base==b['audit']
    assert all(old[k]==new[k]for k in ['rejected_ids','ride_minutes','pax','cargo'])
    assert base['trips']-after['trips']==len(donors)
    assert abs(after['km']-base['km']-cost.km)<1e-7 and abs(after['energy']-base['energy']-cost.e)<1e-7
    assert after['ontime_cargo']>=base['ontime_cargo'] and after['cargo_late_min']<=base['cargo_late_min']+1e-7
    pending={a-n:rs[j]for j in donors for a in rs[j].l}
    origin=set(pending);shared=ok=okshare=inc=latepick=later=0
    for j,path in change.items():
        r=rs[j];assert r.mixed
        d,t,kwh,eng,v,_=trace(x,n,path)
        assert d==r.dep and t<=r.ret+EPS
        assert tuple(a for a in path if a in r.t)==r.r
        assert all(v[a]==r.t[a]for a in r.r)
        base_op=encounters(x,n,r.r);op=encounters(x,n,path)
        inc+=sum(op[k]>u for k,u in base_op.items())
        on=joint(x,n,path)
        for k in path:
            if k not in pending:continue
            src=pending.pop(k);a=k+n
            assert v[a]<=max(x['time_windows'][a-1][1],src.t[a])+EPS
            latepick+=v[k]>src.t[k]+EPS;later+=v[a]>src.t[a]+EPS
            good=v[a]<=x['time_windows'][a-1][1]
            ok+=good;shared+=k in on;okshare+=good and k in on
    assert not pending
    if mode.startswith('empty'):assert inc==0
    if mode.endswith(('early','pick')):assert not latepick
    if mode.endswith(('early','drop')):assert not later
    return dict(moved=len(origin),joint=shared,timely=ok,joint_ok=okshare,more_stops=inc,later_pick=latepick,later_drop=later,
        gain=after['ontime_cargo']-base['ontime_cargo'],minutes=base['cargo_late_min']-after['cargo_late_min'],
        km=cost.km,energy=cost.e,hosts=len(change),orig=base['plan_sha'],plan=after['plan_sha'],actions=seq)

def main(out):
    s=Source();data=[];counts=collections.Counter()
    potential=collections.defaultdict(list)
    for q in json.loads((D/'screen_a/potential.json').read_text()):
        potential[q['batch'],q['n'],q['i'],q['m'],q['j'],q['mode']].append(q['trip']-1)
    with gzip.open(out/'solutions.jsonl.gz','xt') as dest:
        for meta,b,rs in scenarios(s):
            for mode in MODES:
                active=potential.pop((*meta.values(),mode),[])
                if not active:continue
                edges=edges_for(meta['n'],rs,active,mode)
                solo=[]
                for j in range(1,len(active)+1):
                    for donors in itertools.combinations(active if j==1 else solo,j):
                        best=solve(rs,donors,edges,mode,counts)
                        if j==1 and best:solo.append(donors[0])
                        name=dict(**meta,mode=mode,deleted=' '.join(str(k+1)for k in donors),number=j)
                        balanced=[v for v in best if v.km<=1e-8 and v.e<=1e-8]
                        report=dict(**name,feasible=int(bool(best)),resource=int(bool(balanced)),front=len(best))
                        if best:
                            witness=evidence(rs,donors,(balanced or best)[0],mode,b,s.profiles[meta['n']])
                            print(json.dumps({**name,**witness},separators=(',',':')),file=dest)
                            report.update({k:v for k,v in witness.items()if k not in ('orig','plan','actions')})
                        data.append(report)
            if meta['m']=='DRL' and meta['i']%100==0:print(meta,len(data),counts,flush=True)
    assert not potential
    cols=dict.fromkeys((k for row in data for k in row),'')
    table(out/'covers.csv',[cols|r for r in data])
    print(len(data),counts)
if __name__=='__main__':main(fresh())
