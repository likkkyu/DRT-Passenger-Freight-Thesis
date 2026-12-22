"""First action after which a delivered parcel can no longer arrive on time.
Fixed prefixes, straight-line lower bound, no assertion about downstream feasibility."""
import sys, math, json, tarfile
from dataio import Archive, E, rows, output, table, check, sha
from delay import clock, compare, average
from collections import Counter
PAIR=E/'thesis_pair_20261221'
sys.path.insert(0,str(PAIR))
from audit_pairs import cases as samples

KINDS=('pickup_late_already','other_cargo_pick','other_cargo_drop','pax_pick','pax_drop')

def erosion(x,n,seq,times):
    xy=[x['depot'],*x['loc']]
    w=x['time_windows']
    def drive(i,j):
        return math.dist(xy[i],xy[j])*10/25
    def bound(t,loc,k):
        return (w[k+n-1][1]-t-drive(loc,k+n))*60
    carried={}
    lost={}
    at=0
    stats=Counter({k:0 for k in KINDS})
    stats.update(delivered=len(times),late=0,late_min=0,changed_from_ok=0,
       mixed_late=0,pure_late=0,slack_at_pick=0,late_slack_at_pick=0,late_after_bound_min=0,
       could_arrive_direct_pre=0,low_slack_10=0,limiting_time_16=0,unclipped_late=0)
    for a in seq:
        if a==2*n+1:
            check(not at,'reject')
            continue
        if not a:
            check(not carried and not lost,'route')
            stats['mixed_late' if mixed else 'pure_late']+=trip_late
            at=0
            continue
        dt=drive(at,a)
        if not at:
            t=max(10,w[a-1][0]-dt)
            mixed=False
            trip_late=0
        k=(a-1)%n+1
        pax=bool(x['node_type'][k-1])
        mixed|=pax
        arr=t+dt
        finish=max(arr,w[a-1][0])+.05
        if not pax and a>n:
            start_slack=carried.pop(k)
            late=times[k][1]
            check(abs(times[k][0]-arr*60)<1.e-7 and (late>0)==(k in lost),'late classification')
            if late:
                trip_late+=1
                stats['late']+=1
                stats['late_min']+=late
                stats['late_slack_at_pick']+=start_slack
                stats['unclipped_late']+=w[a-1][1]<16
                kind,prev,now=lost.pop(k)
                stats[kind]+=1
                stats['changed_from_ok']+=kind!=KINDS[0]
                stats['could_arrive_direct_pre']+=prev>=0
                stats['low_slack_10']+=0<=prev<=10
                check(-now<=late+1.e-7,'lower bound')
                stats['late_after_bound_min']+=late+now
        for j in carried:
            if j in lost:
                continue
            now=bound(finish,a,j)
            if now<0:
                prev=bound(t,at,j)
                check(prev>=0,'missed threshold')
                kind=('pax' if pax else 'other_cargo')+('_pick' if a<=n else '_drop')
                lost[j]=(kind,prev,now)
        if not pax and a<=n:
            slack=bound(finish,a,k)
            carried[k]=slack
            stats['slack_at_pick']+=slack
            stats['limiting_time_16']+=w[k+n-1][1]==16
            if slack<0:
                lost[k]=(KINDS[0],slack,slack)
        t=finish
        at=a
    check(at==0 and not carried and sum(stats[k] for k in KINDS)==stats['late'],'total')
    return dict(stats)

def measures(n,x,best):
    times=clock(n,x,best)
    return times,erosion(x,n,best['actions'],times)

def dev(records,comparisons):
    meta=json.loads((PAIR/'final/audit.json').read_text())
    path=PAIR/'snapshot_final.tar.gz'
    check(sha(path)==meta['snapshot_sha256'],'dev')
    with tarfile.open(path) as z:
        members={m.name:m for m in z}
        for n,ref,alt in [(100,'e10','e9'),(200,'e6','e7')]:
            f=PAIR/f'n{n}_samples.pt'
            check(sha(f)==meta['scales'][str(n)]['sample_sha256'],'samples')
            for i,x in enumerate(samples(f)):
                times={}
                for m in (ref,alt,'TW','NN'):
                    r,=json.load(z.extractfile(members[f'pairs/n{n}/{m}_{i:02d}.json']))['rows']
                    best=dict(actions=r['actions'],audit=dict(cargo=r['cargo'],ontime_cargo=r['cargo_ontime'],
                          cargo_late_min=r['cargo_late_min']))
                    times[m],stats=measures(n,x,best)
                    records.append(dict(source='dev',n=n,i=i,model=m,**stats))
                for v,u in [(alt,ref),(ref,'TW'),(ref,'NN'),(alt,'TW'),(alt,'NN')]:
                    comparisons.append(dict(n=n,i=i,baseline=v+'-'+u,**compare(times[v],times[u])))
            check(i==31,'32 development cases')

def main(out):
    arc=Archive()
    records=[]
    comparisons=[]
    dev(records,comparisons)
    for n in (100,200,25,50):
        for i,x in arc.scenarios(n):
            for m in ('DRL','GA','SA'):
                vals=[measures(n,x,arc.winner(n,i,m,j))[1] for j in range(1 if m=='DRL' else 5)]
                records.append(dict(source='formal',n=n,i=i,model=m,**average(vals)))
    table(out/'slack.csv',records)
    table(out/'dev_pairs.csv',comparisons)
    totals=[]
    for src,n,m in sorted({(r['source'],r['n'],r['model']) for r in records}):
        group=[{k:v for k,v in r.items() if k not in ('source','model')} for r in records
               if (r['source'],r['n'],r['model'])==(src,n,m)]
        s=average(group)
        totals.append(dict(source=src,n=n,model=m,scenes=len(group),**s))
        if n>=100:
            print(src,n,m,*[round(s[k],3) for k in ('late',*KINDS,'pure_late')])
    table(out/'slack_means.csv',totals)
    table(out/'dev_means.csv',[dict(n=n,baseline=m,**average([r for r in comparisons if
         (r['n'],r['baseline'])==(n,m)])) for n,m in sorted({(r['n'],r['baseline']) for r in comparisons})])

if __name__=='__main__':
    main(output(sys.argv[1]))
