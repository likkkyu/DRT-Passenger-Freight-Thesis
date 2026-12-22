"""Retain service times, price the extra mileage, and distinguish shared trips from simultaneous onboard time."""
from protect import *
def main(out):
    f=D/out;check(f.parent==D);f.mkdir()
    rows=[];pickups=[]
    data={n:dataset(n) for n in [100,200]}
    for item in read(D/'stable/witnesses.json'):
        n,e,i=item['n'],item['e'],item['i']
        x=data[n][i]
        z=item['chosen']
        if not (z['goods'] and z['fixed'] and z['ontime']):continue
        old=item['original'];new=z['nodes'];k=z['k']
        before=times(x,old);after=times(x,new)
        check([a for a in new if a not in (k,n+k)]==old,'sequence')
        change=max(abs(before[u]-after[u])*3600 for u in before)
        check(change<1e-6 and after[k+n]<=x['time_windows'][k+n-1][1]+1e-12,'time')
        p=[u for u in old if u<=n and x['node_type'][u-1]]
        xy=[x['depot']]+x['loc']
        i1=new.index(k);i2=new.index(k+n)
        travel=[dist(xy[new[j]],xy[new[j+1]])*10 for j in range(i1,i2)]
        share=sum(travel[j-i1] for j in range(i1,i2) if any(new.index(u)<=j<new.index(u+n) for u in p))
        rows.append(dict(n=n,e=e,i=i,profile=x['sha'],pax_orders=len(p),extra=k,minutes=(after[0]-after[-1])*60,max_change_sec=change,
            km_delta=feas(x,n,new)['km']-feas(x,n,old)['km'],onboard_km=sum(travel),shared_km=share,
            direct=10*dist(xy[k],xy[k+n]),kg=round(20*x['demand_cargo'][k-1])))
        if (n,e,i)==(200,7,0):
            a=read(D/'mask_a/prefix.json')[3]['proba']
            print('rank',k,1+sum(v>a[str(k)] for v in a.values()),a[str(k)],rows[-1])
            table(f/'clock.csv',[dict(node=u,original=before.get(u),after=after[u]) for u in [-1]+new+[0]])
            seq=read(D/'insert/witness.json')['actions']
            used={q for q in seq[9:] if q<=n and q>0}
            check(k not in used,'other trip conflict')
            seq[:8]=new
            full=evaluate(x,seq,Scenario(n,34))
            (f/'combined.json').write_text(json.dumps(dict(actions=seq,checked=full),indent=1))
    table(f/'trip.csv',rows)
    for g in (rows,[r for r in rows if r['pax_orders']]):
        print(len(g),len({(r['n'],r['i']) for r in g}),sum(r['shared_km']>0 for r in g),sum(r['km_delta'] for r in g),min(r['km_delta'] for r in g),max(r['km_delta'] for r in g))
    for n,e in [(100,9),(100,10),(200,6),(200,7)]:
        f0=[]
        for i,x in enumerate(data[n]):
            a=plan(n,e,i)
            rec,q=verify(a,x,n)
            for route in q:
                if len(route)<8:continue
                s=times(x,route)
                for k in route:
                    if k<=n:
                        late=(s[k]-x['time_windows'][k-1][1])*3600
                        if late>1e-6:pickups.append(dict(n=n,e=e,i=i,node=k,pax=int(x['node_type'][k-1]),late_seconds=late))
    if pickups:table(f/'pickup.csv',pickups);print(pickups)
if __name__=='__main__':main(sys.argv[1])
