"""Direct replay of the original time certificates, with passenger and consignment IDs."""
from mirror import *
import math,collections,statistics
X=read(D/'frozen/data.json')
R={(r['instance'],r['cap'],r['minimum']):r for r in map(json.loads,(ROOT/S/'rows.jsonl').read_text().splitlines())}
check(len(R)==256 and sha(ROOT/S/'rows.jsonl')==read(D/'restore_a/original.log')['rows_sha256'])
EPS=1e-7
def pax(i):return {k for k in range(1,51) if X[i]['node_type'][k-1]}
def extract(i,v,f,m,tol=.006):
    x=X[i];xy=[x['depot']]+x['loc']
    pm=pax(i);routes=v['routes']
    cargo={};p={};served=set();seen=set();err=collections.defaultdict(float)
    km=empty=0.
    chains=v['chains']
    check(len(chains)<=f and len(routes)<=9 and sorted(j for chain in chains for j,_ in chain)==list(range(len(routes))),'assignment')
    for chain in chains:
        ready=0.
        for j,(dep,starts,back) in chain:
            q=routes[j];check(dep>=ready-EPS and dep<=360+EPS and len(q)>=2*m)
            t=dep;prev=0;on={};h=g=0;orders=[]
            for u,s in zip(q,starts,strict=True):
                k=(u-1)%50+1
                a,b=[(z-10)*60 for z in x['time_windows'][u-1]]
                length=math.dist(xy[prev],xy[u])*10;km+=length
                if not on:empty+=length
                arr=t+2.4*length
                check(abs(max(a,arr)-s)<EPS,'service',arr,a,s)
                if u<=50:
                    err['pickup']=max(err['pickup'],s-b)
                    check(k not in seen,'duplicate');seen.add(k);on[k]=s
                    if k in pm:orders.append(u)
                else:
                    start=on.pop(k);served.add(k)
                    if k in pm:
                        err['ride']=max(err['ride'],s-start-3-min(70.,30+24*math.dist(xy[k],xy[u])))
                        p[k]=(start,s);orders.append(u)
                    else:cargo[k]=(start,s,max(0.,arr-b))
                h+=round(x['demand_passenger'][u-1]*15);g+=round(x['demand_cargo'][u-1]*20)
                check(0<=h<=15 and 0<=g<=20 and len(on)<=6,'load')
                t=s+3;prev=u
            length=math.dist(xy[prev],xy[0])*10;km+=length;empty+=length
            check(not on and h==g==0 and abs(t+length*2.4-back)<EPS)
            err['duration']=max(err['duration'],back-dep-180);err['return']=max(err['return'],back-360)
            for k in orders:
                if k<=50:p[k]+=tuple([tuple(orders),dep,back])
            ready=back+5
    check(max(err.values(),default=0.)<=tol+EPS,'tolerance',i,err)
    check(served==seen==set(p)|set(cargo))
    return dict(p=p,c=cargo,served=served,err=dict(err),km=km,empty=empty,
        trips=len(routes),vehicles=len(chains),late=sum(r[2] for r in cargo.values()),
        timely={k for k,r in cargo.items() if r[2]<=EPS})
def pair(a,b):
    p,q=set(a['p']),set(b['p']);c,d=set(a['c']),set(b['c']);z=p&q
    changed=lambda k:any(abs(a['p'][k][j]-b['p'][k][j])>EPS for j in (0,1))
    return dict(done=len(b['served'])-len(a['served']),pax=len(q)-len(p),cargo=len(d)-len(c),
        gained_pax=len(q-p),lost_pax=len(p-q),gained_goods=len(d-c),lost_goods=len(c-d),common_pax=len(z),
        changed=sum(changed(k) for k in z),delayed=sum(b['p'][k][1]>a['p'][k][1]+EPS for k in z),
        same_service=int(not(p-q) and not any(changed(k) for k in z)),
        changed_pax_sequence=sum(a['p'][k][2]!=b['p'][k][2] for k in z),
        punctual=len(b['timely'])-len(a['timely']),previous_timely_lost=len(a['timely']-b['timely']),
        cargo_later=sum(b['c'][k][2]>a['c'][k][2]+EPS for k in c&d),
        **{field:b[field]-a[field] for field in ('trips','vehicles','km','empty','late')})
def main(out):
    stats=[];delta=[];total=[]
    for kind in ('pool_only','plan'):
        data={}
        for (i,f,m),r in R.items():
            v=r[kind];a=extract(i,v,f,m)
            check(len(a['served'])==v['completed'] and len(a['p'])==v['passenger_completed'] and len(a['c'])==v['cargo_completed'])
            check(abs(a['late']-v['cargo_lateness_minutes'])<EPS and abs(a['empty']-v['empty_km'])<EPS)
            data[i,f,m]=a
            stats.append(dict(kind=kind,i=i,cap=f,m=m,total=v['completed'],pax=len(a['p']),goods=len(a['c']),timely=len(a['timely']),
                trips=a['trips'],vehicles=a['vehicles'],km=a['km'],late=a['late'],**{k:60*a['err'].get(k,0.) for k in ('pickup','ride','duration','return')}))
        for f in (5,6):
            for m in (1,2,6):
                group=[]
                for i in range(32):
                    a=data[i,f,4];b=data[i,f,m];g=pair(a,b)
                    z=dict(kind=kind,i=i,cap=f,m=m,**g)
                    delta.append(z);group.append(z)
                row=dict(kind=kind,cap=f,m=m,n=32,**{k:sum(q[k] for q in group) for k in g},
                    pax_lost_cases=sum(q['lost_pax']>0 for q in group),any_shift=sum(q['changed']>0 for q in group),
                    wins=sum(q['done']>0 for q in group),losses=sum(q['done']<0 for q in group),
                    gain_but_loss=sum(q['done']>0 and q['lost_pax']>0 for q in group))
                total.append(row)
                print(kind,f,m,[row[k] for k in ('done','pax','cargo','trips','lost_pax','gained_pax','pax_lost_cases','changed','any_shift','same_service','gain_but_loss','wins','losses')])
    table(out/'metrics.csv',stats);table(out/'pairs.csv',delta);table(out/'effects.csv',total)
    print([(k,sum(a[k]>EPS*60 for a in stats),max(a[k] for a in stats)) for k in ('pickup','ride','duration','return')])
if __name__=='__main__':main(fresh(sys.argv[1]))
