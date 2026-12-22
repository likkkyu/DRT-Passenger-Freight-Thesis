from replay import *
LIMITS=[(0,999),(3,999),(5,999),(10,999),(999,0),(999,5),(999,10),(999,15)]
def protect(a,b,u,r,reorder=False):
    d=diff(a,b)
    assert d['max_up']<=u+T+Z and d['max_ride']<=r+T+Z
    assert len(b.rows)>=len(a.rows)
    for t,v in zip(a.rows,b.rows):
        assert set(t.seq)==set(v.seq) and (reorder or t.seq==v.seq)
    return d
def main(out):
    b=read(E/'fleet_demand_20261213/fleet/results/routes.gz')
    arms=read(E/'ch4_factorial_20261211/runs.json')
    raw=read(E/'ch4_20261210/results.json')
    joint=read(E/'ch4_20261210/joint.json')
    shift=read(E/'thesis_review_20261213/shift.json')
    gap=read(E/'model_consistency_20261213/gap.json')
    rec=[];fact=[];flow=[];fixed=[];limits=[];intense=[];ordmap=[];en=[]
    for i in ix:
        s=sample(i);a=base(s)
        start=[r.start for r in a.rows]
        ids=set(np.flatnonzero(s.g>0))
        rec.append(dict(**metrics(a),input_p=50-len(ids),input_g=len(ids)))
        filt=lambda rows:[r for r in rows if r['scene']==i]
        grid={};sel={};ctrl={}
        def compare(q):
            assert a.trips==q.trips
            return dict(early_trip=sum(y.start<x.start-T for x,y in zip(a.rows,q.rows)),
             ret_late=sum(y.end>x.end+T for x,y in zip(a.rows,q.rows)),extra_fleet=q.fleet-a.fleet,
             extra_km=q.dist-a.dist,extra_kwh=q.energy-a.energy)
        for r in filt(b):
            u,h=map(int,r['key'].split('_'));f=r['fixed']
            q=replay(s,r['routes']);delta0=protect(a,q,u,h)
            assert not f or q.fleet<=a.fleet
            grid[u,h,f]=q
            fixed.append(dict(b=u,h=h,f=f,**metrics(q),**delta0,**compare(q)))
        assert len(grid)==24
        for r in filt(raw):
            u,h,f,c=(r[k] for k in ['b','h','f','cap'])
            assert r['passenger_routes']==a.rs
            q=replay(s,r['routes'],cap=c)
            protect(a,q,u,h)
            assert q.n==r['cargo'] and set(q.g)<=set(r['orders'])<=ids
            assert r['orders']==sorted(r['orders'],key=lambda x:(s.w[x,1],x))
            if f==1 and c==20:assert grid[u,h,0].rs==q.rs
            if (u,h)==(5,999):
                intense.append(dict(f=f,cap=c,offered=len(r['orders']),**metrics(q),**compare(q)))
                if f==1 and c==20:
                    for n,k in enumerate(r['orders']):
                        ordmap.append(dict(i=i,v=k,rank=n,selected=int(k in q.g)))
        for r in filt(joint):
            q=replay(s,r['routes']);d=diff(a,q)
            assert q.n==r['cargo'] and q.trips==r['trips']
            assert np.allclose([d['max_up'],d['max_ride']],r['maxima'])
            assert d['max_up']<=r['b']+T+Z and d['max_ride']<=r['h']+T+Z
            sel[r['b'],r['h']]=(q,d,r)
        assert list(sel)==LIMITS
        for u,h in LIMITS:
            q,d,r=sel[u,h]
            ls=[(w,z)for w,z,_ in sel.values()if z['max_up']<=u+T+Z and z['max_ride']<=h+T+Z]
            p,v=max(ls,key=lambda x:x[0].n)
            keep=sum(any(set(t.seq)<=set(y.seq)for y in p.rows)for t in a.rows)
            limits.append(dict(b=u,h=h,iterations=r['iterations'],seconds=r['seconds'],solo=q.n,kept=keep,
                **metrics(p),**v))
        for r in filt(shift):
            u,m=r['lim'],r['mode'];q=replay(s,r['routes'],None if m=='free' else start)
            d=protect(a,q,u,u)
            c=compare(q)
            assert np.allclose([t.start for t in q.rows],np.array(r['departure'])*60-600,atol=Z,rtol=0)
            assert np.allclose([t.end for t in q.rows],np.array(r['returned'])*60-600,atol=Z,rtol=0)
            if m=='free':assert q.rs==grid[u,u,0].rs
            if m=='both':assert c['ret_late']==0
            ctrl[u,m]=q
            fixed.append(dict(b=u,h=u,f=m,**metrics(q),**d,**c))
        for r in filt(gap):
            u=r['lim'];v=r['tol'];q=replay(s,r['witness'],start)
            d=protect(a,q,u,u)
            assert d['max_up']<=u+v+Z and d['max_ride']<=u+v+Z and q.excess<=v+Z
            assert all(y.end<=x.end+v+Z for x,y in zip(a.rows,q.rows))
            assert q.n==r['max_count'] and len(q.ok)==r['ontime_at_max']
            initial=ctrl[u,'both']
            en.append(dict(b=u,tol=v,before=initial.n,before_ok=len(initial.ok),**metrics(q)))
        for r in filt(arms):
            ad,ro=r['add'],r['reorder'];q=replay(s,r['routes'])
            assert r['ref']==a.rs and set(r['cargo'])==ids
            d=protect(a,q,5,999,ro)
            assert len(q.rs)==len(a.rs)+r['newtrips'] and (ad or a.trips==q.trips)
            assert np.allclose(np.maximum(0,delta(a,q)[:,:2]),r['delta'])
            old=sum(y.km for y in q.rows[:a.trips]);new=q.dist-old
            assert np.allclose([len(q.mixed),old],r['old']) and np.allclose([q.n-len(q.mixed),new],r['new'])
            fact.append(dict(add=ad,reorder=ro,ref_km=a.dist,old_km=old,new_km=new,new_trips=q.trips-a.trips,
                extra_fleet=q.fleet-a.fleet,new_goods=q.n-len(q.mixed),changed_seq=sum(x.seq!=y.seq for x,y in zip(a.rows,q.rows)),
                **metrics(q),**d))
            ctrl[ad,ro]=q
        for ro in [0,1]:
            for k in sorted(ids):
                w=dict(i=i,reorder=ro,id=k)
                for ad in [0,1]:
                    q=ctrl[ad,ro];v=q.g.get(k)
                    w['role'+str(ad)]='out' if v is None else ('added' if k not in q.mixed else 'co' if k in q.co else 'split')
                    w['trip'+str(ad)]=v[2]+1 if v else ''
                    w['ok'+str(ad)]=int(k in q.ok)
                flow.append(w)
    for file,x,n in [('reference',rec,32),('factorial',fact,128),('flow',flow,1258),('fixed',fixed,960),
                     ('joint',limits,256),('intensity',intense,160),('orders',ordmap,629),('enum',en,128)]:
        assert len(x)==n,(file,len(x))
        write(out,file+'.csv',x)
    save(out,'inputs.json',files)
if __name__=='__main__':main(fresh())
