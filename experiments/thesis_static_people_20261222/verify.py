"""Independent segment-integral replay in hours. Check each original trip & each changed witness."""
from order import source
from people import *
from itertools import zip_longest
def check(s,r,ref=None):
    n=len(s['loc'])//2
    xy=[s['depot']]+s['loc'];tw=s['time_windows'];members={};stamps={};inside=set();co=set()
    u=0;hp=fc=0;km=en=ride=late=trav=sp=sf=wait=0.
    assert len(r)>=8 and len(r)==len(set(r))
    dist=lambda a,b:10*math.dist(xy[a],xy[b])
    dep=t=max(10,tw[r[0]-1][0]-dist(0,r[0])/25)
    if ref:
        close(dep,ref['dep'])
        assert set(r)==set(ref['time'])
    for v in list(r)+[0]:
        x=dist(u,v)
        arr=t+x/25
        km+=x;en+=.18*x*(1+(65*hp+fc)/10000)
        trav+=hp*x/25
        if x>0 and hp:
            co.update(j for j in inside if not s['node_type'][j-1])
        if not v:
            assert not inside and not hp and not fc
            assert arr<=min(16,dep+3)+1e-10
            break
        ident=(v-1)%n+1
        p=round(s['demand_passenger'][ident-1]*15)
        q=round(s['demand_cargo'][ident-1]*20)
        t0=max(arr,tw[v-1][0])
        if v<=n:
            assert ident not in inside
            if ref:
                assert t0<=ref['time'][v]+1e-10
                t0=ref['time'][v]
            assert t0<=tw[v-1][1]+1e-10
            wait+=(t0-arr)*hp
            if p:sp+=.05*hp
            else:sf+=.05*hp
            hp+=p;fc+=q;inside.add(ident)
        else:
            assert ident in inside
            if ref:assert t0<=ref['time'][v]+1e-10
            wait+=(t0-arr)*hp
            if p:
                minutes=60*(t0-stamps[ident]-.05)
                assert minutes<=min(70,dist(ident,v)*2.4+30)+1e-7 and t0<=tw[v-1][1]+1e-10
                members[ident]=minutes;ride+=p*minutes;sp+=.05*(hp-p)
            else:
                sf+=.05*hp
                late+=max(0,arr-tw[v-1][1])*60
            hp-=p;fc-=q;inside.remove(ident)
        assert 0<=hp<=15 and 0<=fc<=20 and len(inside)<=6
        stamps[v]=t0;u=v;t=t0+.05
    close(ride,60*(trav+sp+sf+wait))
    if ref:
        assert arr<=ref['ret']+1e-10 and km<=ref['km']+1e-8 and en<=ref['en']+1e-8
        assert late<=ref['late']+1e-7 and ride<ref['ride']-1e-8
        assert all(t<=ref['members'][j]+1e-7 for j,t in members.items())
    return dict(ride=ride,travel=trav*60,service_p=sp*60,service_f=sf*60,wait=wait*60,late=late,dep=dep,ret=arr,km=km,en=en,time=stamps,members=members,co=co)
def main(out,formal,traces):
    out.mkdir()
    load=lambda t: (int(t['n']),int(t['i']),t['method'],int(t['rep']))
    old={load(z):z for z in rows(formal/'runs.csv')}
    gains=iter(rows(traces/'gains.csv'));details=[];count=0
    with gzip.open(traces/'changes.jsonl.gz')as f:
        for s,runs in source():
            for tag,trips in runs.items():
                row=next(gains);key,changes=json.loads(next(f));assert tuple(key)==tag==(int(row['n']),int(row['i']),row['m'],int(row['j']))
                rec=old.pop(tag)
                obj=Counter()
                for i,r in enumerate(trips):
                    q=check(s,r)
                    obj.update({k:q[k] for k in ('ride','service_p','service_f','wait','travel')})
                    count+=1
                    if str(i)not in changes:continue
                    for m,route in enumerate(changes[str(i)]):
                        if not route:continue
                        if not m:
                            sel=lambda a:[t for t in a if s['node_type'][t-1]]
                            assert sel(r)==sel(route)
                        b=check(s,route,q);u=str(m)
                        obj['changed'+u]+=1;obj['save'+u]+=q['ride']-b['ride']
                        obj['km'+u]+=q['km']-b['km'];obj['energy'+u]+=q['en']-b['en']
                        obj['earlier'+u]+=sum(round(15*s['demand_passenger'][j-1]) for j,r0 in q['members'].items()if r0-b['members'][j]>1e-7)
                        obj['lost_joint'+u]+=len(q['co']-b['co']);obj['gain_joint'+u]+=len(b['co']-q['co'])
                for k in ('ride','service_p','service_f','wait'):
                    close(obj[k],float(rec[k]))
                close(obj['travel'],float(rec['direct'])+float(rec['drive_extra']))
                for k in ['ride']+[v+str(i)for i in range(2)for v in ('changed','save','km','energy')]:close(obj[k],float(row[k]))
                details.append(dict(n=tag[0],i=tag[1],m=tag[2],j=tag[3],persons=rec['people'],**{k+str(m):obj[k+str(m)]for m in (0,1)for k in ('earlier','lost_joint','gain_joint')}))
        assert not old and next(f,None) is None and next(gains,None) is None
    table(out/'details.csv',details)
    print(count,len(details),flush=True)
if __name__=='__main__':main(*(P/x for x in sys.argv[1:]))
