"""Per-order reconstruction. Late minutes are positive parts of arrival delays.
Compare DRL and each other plan only within one sample. No reoptimization."""
import sys
from statistics import fmean
import math
from dataio import Archive, rows, check, output, table

COMP=('pickup','travel','pax_service','cargo_service','wait')

def clock(n,x,best):
    xy=[x['depot'],*x['loc']]
    windows=x['time_windows']
    at=0
    orders={}
    starts={}
    for a in best['actions']:
        if a==2*n+1:
            check(at==0,'reject')
            continue
        if not a:
            check(not starts,'load at depot')
            at=0
            continue
        dt=math.dist(xy[at],xy[a])*10/25
        lo,hi=windows[a-1]
        if not at:
            t=max(10,lo-dt)
            drive=wait=0.
            ps=cs=0
        arr=t+dt
        drive+=dt*60
        begin=max(arr,lo)
        k=(a-1)%n+1
        pax=x['node_type'][k-1]
        if not pax and a>n:
            start,tr,p,c,w=starts.pop(k)
            values=(start,drive-tr,ps-p,cs-c,wait-w)
            check(abs(sum(values)+3-arr*60)<1.e-7 and k not in orders,'intervals')
            orders[k]=(arr*60,max(0.,arr-hi)*60,values)
        wait+=(begin-arr)*60
        if pax:
            ps+=3
        else:
            cs+=3
            if a<=n:
                starts[a]=(begin*60,drive,ps,cs,wait)
        t=begin+.05
        at=a
    ref=best['audit']
    check(at==0 and not starts and len(orders)==ref['cargo'] and
          sum(v[1]==0 for v in orders.values())==ref['ontime_cargo'] and
          abs(sum(v[1] for v in orders.values())-ref['cargo_late_min'])<1.e-7,'clock')
    return orders

def compare(a,b):
    common=sorted(a.keys()&b.keys())
    sums={group+'_'+c:0. for group in ('arrival','late','lost','gained') for c in COMP}
    sums.update(cargo_both=len(common),delta_late_min_common=0.,delta_ontime_common=0,
                only_other_punctual_both=0,only_drl_punctual_both=0)
    sums['delta_late_min_unique']=sum(a[k][1] for k in a.keys()-b.keys())-sum(b[k][1] for k in b.keys()-a.keys())
    sums['delta_ontime_unique']=sum(a[k][1]==0 for k in a.keys()-b.keys())-sum(b[k][1]==0 for k in b.keys()-a.keys())
    for k in common:
        ar,al,aa=a[k]
        br,bl,bb=b[k]
        diff=ar-br
        if al>0 and bl>0:
            w=1.
        elif al==bl==0:
            w=0.
        else:
            w=(al-bl)/diff
        check(-1e-8<=w<=1+1e-8,'clip')
        lost=al>0 and bl==0
        gained=bl>0 and al==0
        sums['only_other_punctual_both']+=lost
        sums['only_drl_punctual_both']+=gained
        sums['delta_ontime_common']+=gained-lost
        sums['delta_late_min_common']+=al-bl
        for c,u,v in zip(COMP,aa,bb):
            sums['arrival_'+c]+=u-v
            sums['late_'+c]+=w*(u-v)
            if lost:
                sums['lost_'+c]+=u-v
            if gained:
                sums['gained_'+c]+=u-v
    check(abs(sum(sums['late_'+c] for c in COMP)-sums['delta_late_min_common'])<1.e-6,'late')
    return sums

def average(xs):
    return {k:fmean(r[k] for r in xs) for k in xs[0] if k not in ('i','n','baseline')}

def main(d):
    arc=Archive()
    refs={(int(r['n']),int(r['i']),r['baseline']):r for r in rows(arc.directory/'paired_orders.csv')}
    cases=[]
    for n in (100,200,25,50):
        for i,x in arc.scenarios(n):
            drl=clock(n,x,arc.winner(n,i))
            for m in ('GA','SA'):
                stats=average([compare(drl,clock(n,x,arc.winner(n,i,m,j))) for j in range(5)])
                ref=refs.pop((n,i,m))
                for key in stats.keys()&ref.keys():
                    check(abs(stats[key]-float(ref[key]))<1e-6,n,i,m,key)
                cases.append(dict(n=n,i=i,baseline=m,**stats))
    check(not refs,'missing')
    table(d/'cases.csv',cases)
    results=[]
    for n in (25,50,100,200):
        for m in ('GA','SA'):
            group=[r for r in cases if r['n']==n and r['baseline']==m]
            s=average(group)
            results.append(dict(n=n,baseline=m,scenes=len(group),**s))
            print(n,m,*[round(s['late_'+c],3) for c in COMP],round(s['delta_late_min_common'],3))
    table(d/'summary.csv',results)

if __name__=='__main__':
    main(output(sys.argv[1]))
