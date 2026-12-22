"""Fixed-route endpoint remeasurement. Streaming over sealed action sequences."""
from pathlib import Path
import sys,math,json,time,gzip,itertools
from collections import defaultdict,Counter
from statistics import fmean
D=Path(__file__).resolve().parent
M=D.parent/'thesis_static_mechanisms_20261222'
C=D.parent/'thesis_static_mac_close_20261222'
TR=D.parent/'thesis_static_trip_ceiling_20261222'
sys.path.insert(0,str(TR))
from core import cases,Archive,rows,table,check,sha,freeze,Instance
from delay import clock
from model import cargo_fee
WINDOWS=(0,30,60,90,360)

def output(name):
    out=D/name
    check(not out.exists() and out.parent==D,'use fresh directory')
    out.mkdir()
    return out

def score_one(n,x,r,p):
    ref=r.get('audit')
    if not ref:
        ref=dict(ontime_cargo=r['cargo_ontime'],cargo=r['cargo'],cargo_late_min=r['cargo_late_min'],
            energy=r['energy_kwh'],trips=r['trips'],unserved=r['rejected'])
    o=clock(n,x,dict(actions=r['actions'],audit=ref))
    cargo=n-sum(x['node_type'][:n])
    rows0=dict(demand=int(cargo),served=len(o),rejected=ref['unserved'],trips=ref['trips'])
    old=[v[1] for v in o.values()]
    late=sum(old)
    fee=cargo_fee(late)
    per=sum(cargo_fee(z) for z in old)
    linear=.06*late
    noncargo=ref['energy']/p['energy_cost_raw']+60*ref['trips']/p['vehicle_cost_norm']+575*ref['unserved']
    multiplier=2.5/p['cargo_delay_cost_raw']
    check(fee+1e-7>=per and per+1.e-7>=linear,'convexity')
    check(abs(noncargo+fee*multiplier-ref.get('objective',noncargo+fee*multiplier))<1.e-6,'fee')
    rows0.update(legacy=fee,per=per,linear=linear,excess=fee-per,overcharged=int(fee-per>1e-7),
        J=noncargo+fee*multiplier,J_order=noncargo+per*multiplier,J_linear=noncargo+linear*multiplier,
        total_late=late,over30=sum(v>30 for v in old),over60=sum(v>60 for v in old),
        over90=sum(v>90 for v in old),max_late=max(old,default=0),run_tier3=int(late>60),
        no_order_tier3=int(late>60 and max(old,default=0)<=60),tier3_sum=max(0,late-60),
        tier3_per=sum(max(0,t-60) for t in old))
    h={b:[] for b in WINDOWS}
    m=Counter()
    for k,(arr,lt,comp) in o.items():
        a=60*x['time_windows'][k-1][1]
        g=60*x['time_windows'][k+n-1][1]
        dest_early=60*x['time_windows'][k+n-1][0]
        direct=math.dist(x['loc'][k-1],x['loc'][k+n-1])*24
        departure_due=a+3+direct
        check(abs(g-min(960,departure_due+60))<.00022,'delivery construction')
        for b in WINDOWS:
            hi=g if b==60 else min(960.,departure_due+b)
            h[b].append(lt if b==60 else max(0.,arr-hi))
        m['done_by']+=max(arr,dest_early)+3<=g
        m['held']+=g==960
        m['in3']+=lt>0 and lt<=3
        m['miss_during_service']+=lt==0 and max(arr,dest_early)+3>g
        m['within_60_pick']+=arr<=comp[0]+3+direct+60
        m['near_boundary']+=abs(g-arr)<.00022
    for k in ['done_by','held','miss_during_service','within_60_pick','near_boundary','in3']:rows0[k]=m[k]
    for b,z in h.items():
        rows0['hit'+str(b)]=sum(t==0 for t in z)
        rows0['clean'+str(b)]=int(not any(z))
        rows0['minutes'+str(b)]=sum(z)
    check(rows0['hit60']==ref['ontime_cargo']==rows0['done_by']+rows0['miss_during_service'],'event')
    check(rows0['hit360']==len(o) and rows0['hit0']<=rows0['hit30']<=rows0['hit60']<=rows0['hit90']<=len(o),'nested')
    return rows0

def ranks(rs):
    check(len(rs)==5,'replicates')
    result={}
    ref=min(range(5),key=lambda j:rs[j]['J'])
    for field,key in [('per','J_order'),('linear','J_linear')]:
        best=min(range(5),key=lambda j:rs[j][key])
        a=rs[ref]
        b=rs[best]
        result[field+'_changed']=int(a[key]-b[key]>1e-7)
        result[field+'_different_index']=int(best!=ref)
        result[field+'_reject']=b['rejected']-a['rejected']
        result[field+'_ontime']=b['hit60']-a['hit60']
        result[field+'_minutes']=b['total_late']-a['total_late']
        result[field+'_value']=b[key]-a[key]
        inv=[(u,v) for u,v in itertools.combinations(rs,2) if abs(u['J']-v['J'])>1e-7 and
                abs(u[key]-v[key])>1e-7 and (u['J']-v['J'])*(u[key]-v[key])<0]
        result[field+'_inverted']=len(inv)
        check(all(u['rejected']==v['rejected'] for u,v in inv) and not result[field+'_reject'],'rejection change')
    return result

def main(out,src):
    freeze()
    start=time.monotonic()
    archive=Archive(C/'closed')
    profiles={n:archive.config(n)['profile'] for n in [25,50,100,200]}
    records=[]
    order=[]
    for pos,(n,i,x,arms) in enumerate(cases(src)):
        by=defaultdict(list)
        for (m,j),r in arms.items():
            vals=score_one(n,x,r,profiles[n])
            records.append(dict(n=n,i=i,model=m,rep=j,**vals))
            by[m].append(vals)
        for m,g in by.items():
            if m in ('GA','SA'):order.append(dict(n=n,i=i,model=m,**ranks(g)))
        if pos%100==0:print(pos,n,i,round(time.monotonic()-start,2),flush=True)
    check(len(records)==(8404 if src=='formal' else 256),'missing')
    table(out/'runs.csv',records)
    if order:table(out/'ranks.csv',order)
    print(len(records),len(order),round(time.monotonic()-start,2))

if __name__=='__main__':main(output(sys.argv[1]),sys.argv[2])
