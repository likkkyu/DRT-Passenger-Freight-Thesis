from common import *
from functools import lru_cache
from multiprocessing import Pool
def chargetime(r,m,d,a):
    t=dep=max(0,a[r[0]][0]-m[0][r[0]])
    prev=0;load=goods=0;km=0.;pick={};starts={};rides={}
    for v in r:
        t=max(t+m[prev][v],a[v][0]);km+=d[prev][v];prev=v
        load+=a[v][2];goods+=a[v][3]
        if load<0 or load>15 or goods<0 or goods>20:return
        if v<=50:
            if v in pick or t>a[v][1]+.006:return
            pick[v]=t+3
            if len(pick)>6:return
            if a[v][2]:starts[v]=t
        else:
            if v-50 not in pick:return
            ride=t-pick.pop(v-50)
            if a[v][2]:
                if ride>a[v-50][4]+.006:return
                rides[v-50]=ride
        t+=3
    t+=m[prev][0];km+=d[prev][0]
    if pick or load or goods or t>360.006 or t-dep>180.006:return
    return km,starts,rides
def make(job):
    x,arm,ref=job
    d,tt,old,a=setup(x)
    d=d.tolist();m=(old if arm in ('frozen','old','oldbuf') else tt).tolist();a=a.tolist()
    ref=[tuple(r) for r in ref]
    @lru_cache(None)
    def score(r):
        return chargetime(r,m,d,a)
    initial={v:t for r in ref for v,t in score(r)[1].items()}
    assert set(initial)==set(v for r in x['ref'] for v in r if v<=50) and len(ref)==len(x['ref'])
    assert all(len(r)>=8 for r in ref)
    assert sorted(sum([list(r) for r in ref],[]))==sorted(sum(x['ref'],[]))
    cargo=x['cargo'];rng=random.Random(20261211+x['scene'])
    best=(0,-sum(score(r)[0] for r in ref));winner=ref.copy()
    for step in range(16000):
        if step%4000==0:
            routes=ref.copy() if step in (0,8000) else winner.copy()
            free=set(cargo)-{v for r in routes for v in r}
        u=rng.random();k=rng.randrange(len(routes));r=routes[k]
        if .16<=u<.36:
            p1=rng.randrange(len(r));p2=rng.randrange(len(r));t=list(r);t.insert(p2,t.pop(p1));cand=tuple(t)
        elif free:
            v=rng.choice(sorted(free));p1,p2=sorted(rng.sample(range(len(r)+2),2));t=list(r);t.insert(p1,v);t.insert(p2,v+50);cand=tuple(t)
        else:cand=r
        if tuple(v for v in cand if a[v][2])!=ref[k]:continue
        val=score(cand)
        if val is None or any(t-initial[v]>5.006 for v,t in val[1].items()):continue
        if len(cand)==len(r) and val[0]>score(r)[0]+1e-8:continue
        routes[k]=cand;free.difference_update(cand)
        quality=(len(cargo)-len(free),-sum(score(t)[0] for t in routes))
        if quality>best:best=quality;winner=routes.copy()
    if arm=='frozen':assert [list(r) for r in winner]==x['routes'],x['scene']
    for r,t in zip(ref,winner):
        assert tuple(v for v in t if a[v][2])==r
        assert max(t0-initial[v] for v,t0 in score(t)[1].items())<=5.006
    assert len(set(sum(winner,())))==len(sum(winner,()))
    return dict(scene=x['scene'],arm=arm,ref=ref,routes=winner,n=best[0])
def plans():
    jobs=[(x,'frozen',x['ref']) for x in scenes]
    for flag,arm in [(0,'old'),(1,'fit'),(2,'buffer'),(4,'oldbuf')]:
        raw=(out/f'plan{flag}.txt').read_text().splitlines()
        assert len(raw)==32
        for x,line in zip(scenes,raw):
            parts=line.split();assert int(parts[0])==x['scene'] and float(parts[1])==0
            seq=iter(map(int,parts[3:]))
            jobs.append((x,arm,[[next(seq) for j in range(n)] for n in seq]))
    return jobs
if __name__=='__main__':
    with Pool(3) as pool0: results=pool0.map(make,plans(),chunksize=4)
    (out/'plans.json').write_text(json.dumps(results))
    for arm in ['frozen','old','fit','buffer','oldbuf']:print(arm,sum(r['n'] for r in results if r['arm']==arm))
