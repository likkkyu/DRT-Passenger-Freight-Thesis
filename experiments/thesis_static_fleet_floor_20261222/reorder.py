"""Enumerate all feasible strict earliest-service sequences on the single problematic trip.
Each fixed prefix has starts max(dep+c_j,b_j), hence an interval of possible departures.
"""
from clocks import *
def enumerate_orders(i,q,ref):
    x=X[i];ps=pax(i)
    keys={u for u in q if u<=50};xy=[x['depot']]+x['loc']
    cost={(a,b):24*math.dist(xy[a],xy[b]) for a in [0]+q for b in [0]+q}
    window={u:tuple(60*(t-10) for t in x['time_windows'][u-1]) for u in q}
    load={u:(round(15*x['demand_passenger'][u-1]),round(20*x['demand_cargo'][u-1])) for u in q}
    on={};seq=[];old=dict(zip(q,ref[1]));calls=0;ok=0
    def walk(at,off,floor,lo,hi,h,g,avail):
        nonlocal calls,ok
        calls+=1
        if off+3*len(avail)+cost[at,0]>180+1e-8:return
        if not avail:
            spec=compile_route(i,tuple(seq),0.)
            if not spec:return
            ok+=1
            # Retiming at fixed order. Minimize the largest absolute shift at a passenger stop.
            first,last,c,b,tm=spec
            def departure(d):
                L,H=first,last
                for u in seq:
                    if (u-1)%50+1 not in ps:continue
                    a,r=tm[u]
                    if r>old[u]+d+1e-9:return
                    H=min(H,old[u]+d-a)
                    if r<old[u]-d-1e-9:L=max(L,old[u]-d-a)
                if L<=H+1e-9:return L
            l,r=0.,360.
            for _ in range(45):
                mid=(l+r)/2
                if departure(mid) is None:l=mid
                else:r=mid
            cert=journey(spec,departure(r))
            plan=dict(routes=[list(seq)],chains=[[(0,cert)]])
            z=extract(i,plan,1,4,0.)
            starts=dict(zip(seq,cert[1]))
            d={u:starts[u]-old[u] for u in q if (u-1)%50+1 in ps}
            yield dict(nodes=list(seq),cert=cert,shifts=d,max_abs=max(map(abs,d.values())),max_push=max(0.,max(d.values())),
                min_shift=min(d.values()),early=sum(d[u]<-EPS for u in d if u<=50),late=z['late'],km=z['km'],
                same_order=int([u for u in seq if u in d]==[u for u in q if u in d]))
            return
        for u in sorted(avail):
            if u>50 and u-50 not in on:continue
            hh,gg=h+load[u][0],g+load[u][1]
            if hh>15 or gg>20 or (u<=50 and len(on)>=6):continue
            a=off+cost[at,u];b=max(floor+cost[at,u],window[u][0])
            L,H=lo,hi
            if u<=50:
                H=min(H,window[u][1]-a)
                if b>window[u][1]+1e-8:continue
            elif u-50 in ps:
                co,fl=on[u-50];gap=3+min(70.,30+cost[u-50,u])
                if a-co>gap+1e-8:continue
                if b-fl>gap+1e-8:L=max(L,b-co-gap)
            L=max(L,b+3+cost[u,0]-180)
            if L>H+1e-8:continue
            if u<=50:on[u]=(a,b)
            else:orig=on.pop(u-50)
            seq.append(u)
            yield from walk(u,a+3,b+3,L,H,hh,gg,avail-{u})
            seq.pop()
            if u<=50:del on[u]
            else:on[u-50]=orig
    yield from walk(0,0.,-math.inf,0.,360.,0,0,set(q))
    print('prefixes',calls,'solutions',ok)
def main(out):
    v=R[3,5,4]['plan'];q=v['routes'][2]
    ref=next(t for ch in v['chains'] for j,t in ch if j==2)
    versions=list(enumerate_orders(3,q,ref))
    save(out/'choices.json',versions)
    print('count',len(versions),'same order',sum(v['same_order'] for v in versions))
    best=min(versions,key=lambda v:(v['max_abs'],v['late'],v['km']))
    print(best)
    plans=[]
    for (i,f,m),r in sorted(R.items()):
        if i!=3:continue
        for k in ('pool_only','plan'):
            v=r[k];trips=v['routes'].copy()
            check(trips[2]==q and [[j for j,_ in ch] for ch in v['chains'] if any(j==2 for j,t in ch)]==[[2]])
            trips[2]=best['nodes'];a=assign(i,trips,[[j for j,_ in ch] for ch in v['chains']],0.)
            for ch in a['chains']:
                if ch[0][0]==2:ch[0][1]=best['cert']
            b=extract(i,a,f,m,0.);old=extract(i,v,f,m)
            check(old['served']==b['served'] and old['timely']==b['timely'],'membership')
            plans.append(dict(i=i,f=f,m=m,kind=k,delta_km=b['km']-old['km'],delta_late=b['late']-old['late'],**a))
    save(out/'plans.json',plans)
if __name__=='__main__':main(fresh(sys.argv[1]))
