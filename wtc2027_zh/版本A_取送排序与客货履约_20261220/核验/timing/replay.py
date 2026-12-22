"""Independent scalar replay. No use of State, model, search, tensor score or insertion implementation."""
import math, hashlib, json
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def replay(s,seq,n,p):
    xy=[s['depot']]+s['loc'];tw=s['time_windows']
    tp=[int(x) for x in s['node_type']]
    assert len(xy)==2*n+1 and len(tw)==2*n and tp[:n]==tp[n:]
    assert set(tp).issubset({0,1})
    h=[int(round(x*15)) for x in s['demand_passenger']]
    f=[int(round(x*20)) for x in s['demand_cargo']]
    assert h[n:]==[-x for x in h[:n]] and f[n:]==[-x for x in f[:n]]
    assert all((1<=h[i]<=4 and not f[i]) if tp[i] else (1<=f[i]<=3 and not h[i]) for i in range(n))
    def dist(a,b):return math.dist(xy[a],xy[b])*10
    current=load_h=load_f=done=0
    trips=[];onboard={};pending=set(range(n));rejected=set();served=set()
    # Same reject tie-break, implemented as a sorted pointer never revisiting allocated orders.
    priority=iter(sorted(pending,key=lambda i:(tw[i][1],i)))
    ontime=set();shared=set();mileage=energy=overlap=cargo_late=pax_late=0.
    least=math.inf
    for a in seq:
        assert type(a)==int and 0<=a<=2*n+1
        if a==2*n+1:
            assert current==0 and not onboard and not done and pending
            i=next(i for i in priority if i in pending)
            pending.remove(i);rejected.add(i)
            continue
        if not current:
            assert 1<=a<=n
            t=dep=max(10,tw[a-1][0]-dist(0,a)/25)
        d=dist(current,a);mileage+=d
        energy+=d*.18*(1+(65*load_h+load_f)/10000)
        if load_h and load_f:
            shared.update(k for k in onboard if f[k]);overlap+=d
        t+=d/25;current=a
        if not a:
            assert not onboard and load_h==load_f==0 and done>=4
            least=min(least,16-t,dep+3-t)
            trips.append(done);done=0
            assert len(trips)<=(n+5)//6
            continue
        i=(a-1)%n;arr=t
        start=max(arr,tw[a-1][0]);t=start+.05
        least=min(least,16-t)
        if a<=n:
            assert i in pending
            least=min(least,tw[i][1]-start)
            pending.remove(i);onboard[i]=t
            assert len(onboard)<=6
        else:
            assert i in onboard and i not in served and i not in rejected
            duration=start-onboard.pop(i);assert duration>=0
            late=max(0.,arr-tw[a-1][1])*60
            if tp[i]:
                least=min(least,70/60-duration,dist(i+1,a)/25+.5-duration)
                pax_late+=late
            else:cargo_late+=late
            if not late:ontime.add(i)
            served.add(i);done+=1
        load_h+=h[a-1];load_f+=f[a-1]
        assert 0<=load_h<=15 and 0<=load_f<=20
    assert current==0 and not onboard and not pending and done==0
    assert len(served)==sum(trips) and n==len(served)+len(rejected) and not served&rejected
    assert least>=-1e-12,('negative time margin (s)',least*3600)
    assert pax_late<=1e-10,pax_late
    freight_charge=.06*cargo_late+.12*max(0.,cargo_late-30)+.18*max(0.,cargo_late-60)
    J=(energy/p['energy_cost_raw']+1.5*pax_late/p['passenger_delivery_delay_cost_raw']
        +2.5*freight_charge/p['cargo_delay_cost_raw']+60*len(trips)/p['vehicle_cost_norm']+575*len(rejected))
    pn=sum(tp[:n]);pp=sum(tp[i] for i in served);pot=sum(tp[i] for i in ontime)
    return dict(total=len(served),passenger=pp,cargo=len(served)-pp,pn=pn,cn=n-pn,unserved=len(rejected),
        ontime=len(ontime),ontime_cargo=len(ontime)-pot,ontime_pax=pot,trips=len(trips),trips4=trips.count(4),
        km=mileage,co_km=overlap,co_count=len(shared),energy=energy,cargo_late_min=cargo_late,objective=J,
        margin_secs=least*3600 if trips else '',plan_sha=digest(seq))
