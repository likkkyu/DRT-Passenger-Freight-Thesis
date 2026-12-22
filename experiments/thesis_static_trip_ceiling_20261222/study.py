from core import *

def record(s,path,b,m,opt):
    seq,y,calls=opt
    n=s.n
    pickups=[k for k in path if k<=n and not s.pax[k]]
    shift=[(y['times'][k]-b['times'][k])*60 for k in pickups]
    later=[(y['times'][k]-b['times'][k])*60 for k in b['delays']]
    recovered=[k-n for k,d in b['delays'].items() if d>0 and y['delays'][k]==0]
    lost=[k-n for k,d in b['delays'].items() if d==0 and y['delays'][k]>0]
    change=int(list(path)!=seq)
    mixed=any(s.pax[k] for k in path)
    gain=b['count']-y['count']
    check(gain==len(recovered)-len(lost)>=0 and (m=='C' or not lost),'change')
    delta=dict(gain=gain,mixed_gain=gain*int(mixed),recovered=len(recovered),lost=len(lost),
        fewer_minutes=b['minutes']-y['minutes'],km_delta=y['km']-b['km'],energy_delta=y['energy']-b['energy'],
        later_return=int(y['end']>b['end']+1.e-10),pickup_later=sum(v>1.e-7 for v in shift),
        pickup_earlier=sum(v< -1.e-7 for v in shift),pickup_later_min=sum(max(0.,v) for v in shift),
        served_later=sum(v>1e-7 for v in later),hold_min=y['hold'],changed=change,
        changed_first=int(path[0]!=seq[0]),with_hold=int(y['hold']>1e-7),calls=calls)
    witness=None
    if change:
        witness=dict(path=seq,starts=[y['times'][k] for k in seq],depart=y['depart'],end=y['end'],
          recovered_ids=recovered,lost_ids=lost,**delta)
    return delta,witness

def inspect(n,i,x,arms,exe,out,stats,delays,slack):
    s=Instance(x,n)
    data={}
    queue={}
    plans={}
    clocks={}
    for (m,j),a in arms.items():
        t=[tuple(p) for p in trips(n,a['actions'])]
        ref=a.get('audit')
        if not ref:
            ref=dict(cargo=a['cargo'],ontime_cargo=a['cargo_ontime'],cargo_late_min=a['cargo_late_min'],
                km=a['km'],energy=a['energy_kwh'],trips=a['trips'])
        plans[m,j]=t,ref
        clocks[m,j],v=measures(n,x,dict(actions=a['actions'],audit=ref))
        slack.append(dict(n=n,i=i,method=m,rep=j,**v))
        for p in t:
            if p not in data:data[p]=s.replay(p)
            if data[p]['count']:queue[p]=data[p]
        for k,v in [('km','km'),('energy','energy'),('cargo_late_min','minutes')]:
            check(abs(sum(data[p][v] for p in t)-ref[k])<1.e-6,'value',n,i,m,j,k)
        check(len(t)==ref['trips'] and sum(data[p]['count'] for p in t)==ref['cargo']-ref['ontime_cargo'],'original')
    m0=next(iter(arms))[0]
    for m,j in clocks:
        if j==0 and m!=m0:
            vals=average([compare(clocks[m0,0],o) for (a,r),o in clocks.items() if a==m])
            delays.append(dict(n=n,i=i,baseline=m,**vals))
    results=s.run(exe,queue)
    for (method,j),(t,ref) in plans.items():
        for phase in PHASES:
            base=dict(n=n,i=i,method=method,rep=j,phase=phase)
            agg=Counter()
            for h,p in enumerate(t):
                b=data[p]
                change,w=record(s,p,b,phase,results[p][phase] if p in queue else (list(p),b,0))
                agg.update(change)
                if w:
                    print(json.dumps(dict(**base,trip=h,old=p,**w),separators=(',',':')),file=out)
            stats.append(dict(**base,cargo=ref['cargo'],ontime=ref['ontime_cargo'],
               late=ref['cargo']-ref['ontime_cargo'],minutes=ref['cargo_late_min'],
               after=ref['ontime_cargo']+agg['gain'],**agg))
    return len(queue),sum(r[m][2] for r in results.values() for m in PHASES)

def main(out,source,limit):
    freeze()
    begin=time.monotonic()
    sums=Counter()
    stats=[]
    delays=[]
    slack=[]
    with compiled() as exe, (out/'witnesses.jsonl').open('x') as f:
        for k,(n,i,x,arms) in enumerate(cases(source)):
            if k==limit:break
            q,calls=inspect(n,i,x,arms,exe,f,stats,delays,slack)
            sums.update(unique_late_trips_within_case=q,dfs_calls=calls,scenes=1)
            if k%25==0:print(source,n,i,k,sums,round(time.monotonic()-begin,1),flush=True)
    table(out/'runs.csv',stats)
    table(out/'decomposition.csv',delays)
    table(out/'prefix.csv',slack)
    print(sums,len(stats),round(time.monotonic()-begin,1),flush=True)
    (out/'meta.json').write_text(json.dumps(dict(source=source,limit=limit,**sums,seconds=time.monotonic()-begin,
         programs={name:sha(P/name) for name in ('core.py','inside.cpp','study.py','protocol.md')}),indent=2)+'\n')
if __name__=='__main__':main(output(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
