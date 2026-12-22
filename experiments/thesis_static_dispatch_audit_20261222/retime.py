"""For given paths, can waiting choices preserve commitments and vehicle connections?
Solve lower-bound difference constraints in minutes. No new route generation."""
from fleet import *
from functools import lru_cache

def solve(low,high,edges):
    # Every relaxation is a necessary lower bound. A violation rejects all schedules.
    # A fixed point within all upper bounds supplies its own feasible witness.
    t=list(low)
    for _ in range(len(t)+1):
        changed=False
        for a,b,delta in edges:
            target=t[a]+delta
            if target>t[b]+1e-10:
                t[b]=target
                changed=True
        if any(x>y+1e-8 for x,y in zip(t,high)):
            return None
        if not changed:
            check(all(l-1e-8<=v<=h+1e-8 for l,v,h in zip(low,t,high)),'box')
            check(all(t[b]>=t[a]+d-1.e-8 for a,b,d in edges),'edge')
            return t
    return None

def schedule(s,rs,limit,fixed,chain,pad=5):
    check(len(rs)==s.k,'original trips only')
    times=[interval(s.e,r) for r in s.original]
    low=[]
    high=[]
    edges=[]
    bounds=[]
    for j,r in enumerate(rs):
        dep=len(low)
        pstart=times[j][0]
        low.append(pstart if fixed else 600.)
        high.append(pstart if fixed else 960.)
        pos={}
        u=0
        for a in r:
            h=len(low)
            pos[a]=h
            l,v=s.e.s['time_windows'][a-1]
            low.append(l*60)
            high.append(v*60)
            edges.append((h-1,h,(3 if u else 0)+s.e.distance[u][a]*2.4))
            k=(a-1)%50+1
            if k in s.pax:
                pick,ride,drop=s.pure[j][0][k]
                if a<=50:
                    low[h]=max(low[h],pick)
                    high[h]=min(high[h],pick+limit)
                else:
                    high[h]=min(high[h],drop+limit)
                    bound=min(70.,s.e.distance[k][a]*2.4+30,ride+limit)
                    edges.append((h,pos[k],-3-bound))
            u=a
        ret=len(low)
        low.append(600.)
        high.append(960.)
        edges.append((ret-1,ret,3+s.e.distance[u][0]*2.4))
        edges.append((ret,dep,-180.))
        bounds.append((dep,ret))
    if chain:
        for j,i in fleet(times,pad)[1].items():
            edges.append((bounds[i][1],bounds[j][0],pad))
    result=solve(low,high,edges)
    if result is None:
        return None
    plan=[result[d:r+1] for d,r in bounds]
    # Check the itinerary directly, without consuming the inequality list.
    for j,(r,t) in enumerate(zip(rs,plan)):
        check(t[0]>=600-1e-7 and t[-1]<=960+1e-7 and t[-1]-t[0]<=180+1e-7,'hours')
        if fixed:
            check(abs(t[0]-times[j][0])<=1e-7,'start')
        u=0
        p={}
        for h,a in enumerate((*r,0),1):
            check(t[h]>=t[h-1]+(3 if u else 0)+s.e.distance[u][a]*2.4-1e-7,'drive')
            if not a:break
            left,right=s.e.s['time_windows'][a-1]
            check(left*60-1e-7<=t[h]<=right*60+1e-7,'window')
            if a<=50:p[a]=t[h]
            elif a-50 in s.pax:
                k=a-50
                b,v,d=s.pure[j][0][k]
                m=t[h]-p[k]-3
                check(p[k]>=b-1e-7 and max(p[k]-b,m-v,t[h]-d)<=limit+1e-7,'commitments')
                check(m<=min(70.,30+2.4*s.e.distance[k][a])+1e-7,'ride')
            u=a
    if chain:
        check(all(plan[j][0]>=plan[i][-1]+pad-1e-7 for j,i in fleet(times,pad)[1].items()),'vehicle')
    return plan

def tests(s,paths):
    rows=[]
    for limit in (0,3,5,10):
        for fixed,chain in [(False,False),(True,False),(False,True),(True,True)]:
            plan=schedule(s,paths,limit,fixed,chain)
            yield dict(limit=limit,fixed=int(fixed),chain=int(chain),feasible=int(plan is not None)),plan

def main(out):
    results={j:read(L/f'result_{j}.json') for j in SEEDS}
    examples=read(D/'sensitivity_a/plans.json')
    chosen=[]
    counts=[]
    summary=[]
    for i,b,e in load():
        s=Case(i,b,e)
        check(schedule(s,s.original,0,True,True) is not None,'pure',i)
        cache={}
        def examine(rs):
            key=tuple(map(tuple,rs[:s.k]))
            if key not in cache:
                cache[key]=list(tests(s,key))
            return cache[key]
        for j in SEEDS:
            for m,r in results[j][i].items():
                for row,_ in examine(r['routes']):
                    counts.append(dict(i=i,seed=j,method=m,**row))
        subset=[v for v in examples if v['i']==i and v['strict']=='ok']
        for idx,ex in enumerate(subset):
            for row,plan in examine(ex['routes']):
                chosen.append(dict(i=i,index=idx,optional=ex['optional'],**row))
                if row['feasible'] and row['chain'] and row['limit']==5:
                    summary.append(dict(i=i,index=idx,optional=ex['optional'],fixed=row['fixed'],paths=ex['routes'],times_min=plan))
    table(out/'records.csv',counts)
    table(out/'savings.csv',chosen)
    write(out/'feasible.json',summary)
    groups={}
    for v in counts:
        k=tuple(v[h] for h in ('method','limit','fixed','chain'))
        groups[k]=groups.get(k,0)+v['feasible']
    table(out/'summary.csv',[dict(method=m,limit=l,fixed=f,chain=c,n=v) for (m,l,f,c),v in sorted(groups.items())])
    for m in ('new','load','deadline'):
        print(m,[[groups[m,l,f,c] for f,c in [(0,0),(1,0),(0,1),(1,1)]] for l in [0,3,5,10]])
    for i in (29,61):
        for o in [0,1]:
            g=[v for v in chosen if v['i']==i and v['optional']==o and v['limit']==5]
            print(i,o,len(g)//4,[sum(r['feasible'] for r in g if r['chain']==c and r['fixed']==f) for f,c in [(0,0),(1,0),(0,1),(1,1)]])

if __name__=='__main__':
    main(folder(sys.argv[1]))
