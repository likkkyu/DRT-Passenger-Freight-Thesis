"""Counterexamples to local optimality of archived DRL plans.
One late cargo delivery may move earlier in its own trip. The pick order, trip
memberships and all passenger times are unchanged. No network or queue calls."""
import math, sys, json, tarfile
from dataio import Archive, check, sha, rows, digest, table, output, verify_both
from slack import PAIR, samples


def trace(x,n,path,original=None):
    tw=x['time_windows']
    xy=[x['depot'],*x['loc']]
    pax={}
    lateness={}
    at=0
    dist=0.
    for a in path+[0]:
        leg=math.dist(xy[at],xy[a])*10
        if at==0:
            t=depart=max(10.,tw[a-1][0]-leg/25)
        dist+=leg
        arr=t+leg/25
        if not a:
            if arr>min(16.,depart+3.)+1e-12:
                return None
            return pax,lateness,dist,arr
        lo,hi=tw[a-1]
        start=max(lo,arr)
        if a<=n and start>hi+1e-12:
            return None
        if x['node_type'][a-1]:
            if original and original[0][a]!=start:
                return None
            pax[a]=start
        elif a>n:
            late=max(0.,arr-hi)*60
            if original and late>original[1][a]:
                return None
            lateness[a]=late
        t=start+.05
        at=a


def alternatives(x,n,path):
    base=trace(x,n,path)
    check(base is not None,'original')
    for a,late in base[1].items():
        if late==0:
            continue
        j=path.index(a)
        for p in range(path.index(a-n)+1,j):
            candidate=path[:p]+[a]+path[p:j]+path[j+1:]
            result=trace(x,n,candidate,base)
            if not result or result[1][a]!=0:
                continue
            gain=sum(v>0 for v in base[1].values())-sum(v>0 for v in result[1].values())
            saved=sum(base[1].values())-sum(result[1].values())
            dk=result[2]-base[2]
            check(gain>0 and saved>0 and result[0]==base[0],'change')
            yield (gain,saved,-dk),candidate,(a-n,j,p),dk<=0 and result[3]<=base[3]


def inspect(x,n,seq,profile,meta):
    base,orig=verify_both(x,n,seq,profile)
    start=0
    events=[]
    new=[]
    unrestricted=0
    gain=0
    for end,node in enumerate(seq):
        if node==2*n+1:
            check(end==start,'reject')
            new.append(node)
            start=end+1
        elif node==0:
            path=seq[start:end]
            choices=list(alternatives(x,n,path))
            unrestricted+=max((v[0][0] for v in choices),default=0)
            valid=[v for v in choices if v[-1]]
            if valid:
                (g,s,km),path,(k,j,p),_=max(valid)
                events.append(dict(order=k,step_before=start+j+1,step_after=start+p+1,
                                   mixed=bool(any(x['node_type'][a-1] for a in path)),gain=g))
                gain+=g
            new.extend(path+[0])
            start=end+1
    check(start==len(seq),'unclosed')
    trial,ref=verify_both(x,n,new,profile)
    check(all(orig[k]==ref[k] for k in ('departures','ride_minutes','pax','cargo','rejected_ids','trips')),'changed')
    check(all(a>=b for a,b in zip(orig['returns'],ref['returns'])) and trial['km']<=base['km']+1e-7,'resource')
    check(trial['ontime_cargo']==base['ontime_cargo']+gain and trial['cargo_late_min']<=base['cargo_late_min'],'punctuality')
    row=dict(**meta,late=base['cargo']-base['ontime_cargo'],gain=gain,
        mixed_gain=sum(e['gain'] for e in events if e['mixed']),changed_trips=len(events),
        without_km_return_guard=unrestricted,minutes_saved=base['cargo_late_min']-trial['cargo_late_min'],
        km_saved=base['km']-trial['km'],energy_saved=base['energy']-trial['energy'])
    return row,dict(**meta,sample=digest(x),original=digest(seq),actions=new,events=events,audit=trial)

def main(out):
    arc=Archive()
    stats=[]
    with (out/'witnesses.jsonl').open('x') as f:
        def save(src,n,i,m,x,seq):
            r,w=inspect(x,n,seq,profiles[n],dict(source=src,n=n,i=i,model=m))
            stats.append(r)
            if r['gain']:
                print(json.dumps(w,separators=(',',':')),file=f)
        profiles={n:arc.config(n)['profile'] for n in (100,200,25,50)}
        meta=json.loads((PAIR/'final/audit.json').read_text())
        path=PAIR/'snapshot_final.tar.gz'
        check(sha(path)==meta['snapshot_sha256'],'snapshot')
        with tarfile.open(path) as z:
            members={m.name:m for m in z}
            for n,models in [(100,('e10','e9')),(200,('e6','e7'))]:
                data=PAIR/f'n{n}_samples.pt'
                check(sha(data)==meta['scales'][str(n)]['sample_sha256'],'input')
                for i,x in enumerate(samples(data)):
                    for m in (*models,'TW','NN'):
                        r,=json.load(z.extractfile(members[f'pairs/n{n}/{m}_{i:02d}.json']))['rows']
                        save('dev',n,i,m,x,r['actions'])
        for n in profiles:
            for i,x in arc.scenarios(n):
                save('formal',n,i,'DRL',x,arc.winner(n,i)['actions'])
    table(out/'cases.csv',stats)
    totals=[]
    for src,n,m in sorted({(r['source'],r['n'],r['model']) for r in stats}):
        group=[r for r in stats if (r['source'],r['n'],r['model'])==(src,n,m)]
        sums={k:sum(r[k] for r in group) for k in group[0] if k not in ('source','n','i','model')}
        totals.append(dict(source=src,n=n,model=m,scenes=len(group),improved=sum(r['gain']>0 for r in group),
                           more_energy=sum(r['energy_saved']<0 for r in group),**sums))
        print(src,n,m,*[round(v,3) for v in sums.values()])
    table(out/'summary.csv',totals)

if __name__=='__main__':
    main(output(sys.argv[1]))
