"""Physical verification in minutes, preserving passenger timetable. Reconstruct every maximizing timetable."""
from pack import *
def metrics(x,n,r,departure,locked=None,allow=False,late=None):
    assert len(r)%2==0 and len(r)>=8
    t=departure*60;u=pax=f=0;active=set();seen=set();co=set();carry=set()
    km=energy=kgkm=mix=late_min=0.;points=[x['depot']]+x['loc']
    eps=2e-8
    assert t>=600-eps
    for a in list(r)+[0]:
        d=10*math.dist(points[u],points[a]);km+=d
        kgkm+=d*f;energy+=d*.18*(1+(pax*65+f)/10000)
        if pax>0 and d>0:co.update(carry);mix+=d*f
        t+=2.4*d
        if not a:break
        lo,hi=[q*60 for q in x['time_windows'][a-1]];t=max(lo,t)
        if locked and a in locked:
            target=locked[a]*60;assert t<=target+eps
            t=target
        person=bool(x['node_type'][a-1])
        if person:assert locked and a in locked
        if a>n and not person and late:
            assert t<=late[a]*60+eps
            late_min+=max(0,t-hi)
        else:assert t<=hi+eps
        if not person and not allow:assert pax==0
        if a<=n:
            assert a not in seen;seen.add(a);active.add(a)
            if not person:carry.add(a)
        else:
            active.remove(a-n)
            if not person:carry.remove(a-n)
        f+=round(x['demand_cargo'][a-1]*20);pax+=round(x['demand_passenger'][a-1]*15)
        assert 0<=f<=20 and 0<=pax<=15 and len(active)<=6
        t+=3;u=a
    assert not active and not carry and not pax and not f
    assert t<=min(960,departure*60+180)+eps
    return km,energy,kgkm,mix,len(co),t/60,late_min
def residual(n,x,b,taken,auto):
    cart=[];cost=[]
    for rr in b['extra']:
        r=[v for v in rr if ((v-1)%n+1)not in taken]
        if not r:continue
        if len(r)<8:return
        dep,ret,s=schedule(x,n,rr)
        cap={k:max(s[k],x['time_windows'][k-1][1])for k in rr if k>n}
        if auto:
            d,t,clock=schedule(x,n,r)
            if abs(dep-d)>TOL or t>ret+TOL or any(clock[k]>cap[k]+TOL for k in r if k>n):return
            s=None
        v=metrics(x,n,r,dep,s,False,cap);assert v[5]<=ret+TOL
        cart.append(r);cost.append(v)
    return dict(paths=cart,trips=len(cart),km=sum(v[0]for v in cost),energy=sum(v[1]for v in cost),late=sum(v[6]for v in cost))
def original(n,x,b,edits,until,handle):
    tot=np.zeros(7);taken=set()
    for j,r in enumerate(b['original']):
        path=list(edits.get(j,r));dep,ret,s=schedule(x,n,r)
        assert [u for u in path if x['node_type'][u-1]]==r
        cargo={k for k in path if k<=n and not x['node_type'][k-1]}
        assert not cargo&taken;taken|=cargo
        z=metrics(x,n,path,dep,s,bool(handle));assert z[5]<=until[j]+TOL
        tot+=z
    return taken,tot
def main(out):
    a={(int(r['n']),int(r['i']),int(r['tail']),int(r['handle']),r['kind']):r for r in rows(D/'pack_a/packed.csv')}
    raw=read(D/'pack_a/solutions.json')
    cp={(s['n'],s['i'],s['tail'],s['handle'],s['kind']):s for s in raw}
    records=[];save=[];seen=0;checks=0
    for n,i,key,x,_ in pairs():
        b=read(B/f'{n}_{i:02d}.json');until,chains=blocks(b)
        goods={k for r in b['extra']for k in r if k<=n}
        valid={};counter=0
        for tail,handle in itertools.product(range(2),repeat=2):
            lim=until if tail else b['pax']['returns']
            opt=collections.defaultdict(list)
            for z in edges(x,n,b,lim):
                if z['order']in goods and z['handle']<=handle:opt[z['trip']].append(z)
            hosts={j:schedules(x,n,b,j,vs,lim[j])[0]for j,vs in opt.items()}
            combos=combine(hosts)
            for kind in ('input','booked'):
                tag=(n,i,tail,handle,kind);v=cp.pop(tag);row=a.pop(tag)
                taken,cost=original(n,x,b,{int(q):r for q,r in v['witness'].items()},lim,handle)
                assert len(taken)==v['served']==int(row['best']) and not v['withdraw']
                if kind=='booked':
                    assert taken<=goods and len(taken)==max(m.bit_count()for m in combos)
                seen+=1
            for auto in (0,1):
                for m in sorted(combos,key=lambda q:(-q.bit_count(),q)):
                    use={k for k in goods if m&(1<<k)}
                    if (m,auto)not in valid:
                        valid[m,auto]=residual(n,x,b,use,auto);checks+=1
                    freight=valid[m,auto]
                    if freight is None:continue
                    taken,v=original(n,x,b,combos[m],lim,handle);assert taken==use
                    left={k for r in freight['paths']for k in r if k<=n}
                    assert not taken&left and taken|left==goods
                    assert freight['late']<=b['full']['cargo_late_min']+1.e-6
                    ans=dict(n=n,i=i,tail=tail,handle=handle,auto=auto,available=int(row['best']),
                        served=len(taken),co=int(v[4]),prior=len(b['extra']),after=freight['trips'],
                        kgkm=v[2],mix=v[3],bus_km=v[0],util=v[2]/(20*v[0]),dt_km=v[0]+freight['km']-b['full']['km'],
                        dt_kwh=v[1]+freight['energy']-b['full']['energy_kwh'],late_change=freight['late']-b['full']['cargo_late_min'])
                    records.append(ans);save.append(dict(**ans,edit=combos[m],left=freight['paths']));break
    assert len(records)==seen==512 and not a and not cp
    table(out/'served.csv',records);write(out/'itineraries.json',save);print(seen,len(records),checks)
if __name__=='__main__':main(new())
