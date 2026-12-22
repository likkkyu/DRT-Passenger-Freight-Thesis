"""How much earlier must a vehicle be available for one fewer extra trip?
All variants in the guarded finite archive with a 5 min rider cap are revisited.
Upper bound propagation is independent of the forward timing implementation."""
from guarded import *
from verify_schedules import validate
from report import collect

def latest(s,paths,limit):
    # For every t_b >= t_a + d, cap t_a at t_b - d.
    lower=[]
    upper=[]
    edges=[]
    ends=[]
    for j,r in enumerate(paths):
        start=len(lower)
        lower.append(600.)
        upper.append(960.)
        old=s.pure[j][0]
        pos={}
        prev=0
        for a in r:
            l,h=s.e.s['time_windows'][a-1]
            u=len(lower)
            lower.append(l*60)
            upper.append(h*60)
            pos[a]=u
            edges.append((u-1,u,s.e.distance[prev][a]*2.4+(3 if prev else 0)))
            k=(a-1)%50+1
            if k in old:
                p,m,d=old[k]
                if a<=50:
                    lower[u]=max(lower[u],p)
                    upper[u]=min(upper[u],p+limit)
                else:
                    upper[u]=min(upper[u],d+limit)
                    edges.append((u,pos[k],-3-min(70,30+s.e.distance[k][a]*2.4,m+limit)))
            prev=a
        y=len(lower)
        lower.append(600.)
        upper.append(960.)
        ends.append((start,y))
        edges.append((y-1,y,3+s.e.distance[prev][0]*2.4))
        edges.append((y,start,-180.))
    for a,b in fleet([interval(s.e,r) for r in s.original],5)[1].items():
        edges.append((ends[b][1],ends[a][0],5.))
    for _ in range(len(upper)+1):
        change=False
        for i,j,d in reversed(edges):
            if upper[i]>upper[j]-d+1e-10:
                upper[i]=upper[j]-d
                change=True
        if any(a>b+1e-8 for a,b in zip(lower,upper)):return None
        if not change:
            times=[upper[i:j+1] for i,j in ends]
            reduction=max(0.,max(o[6]*60-t[0] for o,t in zip(s.pure,times)))
            return reduction,times
    return None

def frontier(s,baseline,ref,additional):
    limits,c=tighter(s,ref,additional)
    states=passengers(s,limits,False,5)
    candidates={}
    target=mask(limits)
    for m,(minimum,paths) in states.items():
        need=target^m
        result=c.minimum(need,ref['extra']-1)
        if result and result[1]+minimum<=ref['km']+1e-8:
            check(result[0]==ref['extra']-1,'more than one trip saved')
            candidates[m]=result[1:]
    variants=[]
    for group in s.b['groups']:
        variants.append([(mask(ids(r)&s.goods),tuple(r),distance(s.e,r)) for r in group if (ids(r)&s.goods)<=limits.keys()])
    best=None
    count=0
    min_time=5.
    best_for_time=None
    for choice in product(*variants):
        m=0
        for bits_,r,km in choice:
            if bits_&m:break
            m|=bits_
        else:
            if m not in candidates:continue
            cd,extra=candidates[m]
            total=cd+sum(v[2] for v in choice)
            if total>ref['km']+1e-8:continue
            path=tuple(v[1] for v in choice)
            t=latest(s,path,5)
            check((t is None)==(schedule(s,path,5,False,True) is None),'backward feasibility')
            if t is None:continue
            count+=1
            earlier,times=t
            rank=(earlier,total,path,extra,times)
            if best is None or rank<best:best=rank
            if min_time>0 and latest(s,path,min_time):
                low=0.
                high=min_time
                if latest(s,path,0):high=0.
                for _ in range(21):
                    if high-low<1.e-5:break
                    mid=(low+high)/2
                    if latest(s,path,mid):high=mid
                    else:low=mid
                if best_for_time is None or high<min_time:
                    min_time=high
                    best_for_time=path,extra,latest(s,path,high)[1]
    check(best and best_for_time,'no witness')
    early,km,path,extra,times=best
    sample=dict(i=s.i,sets=len(candidates),options=count,advance_at_five=early,minimum_tolerance=min_time)
    evidence=[]
    for metric,p,z,ts,l in [('advance',path,extra,times,5.),('tolerance',*best_for_time,min_time)]:
        v=record(s,limits,'shared',False,l,p,z,states)
        v['times']=ts
        v['advance']=max(0.,max(x[6]*60-y[0] for x,y in zip(s.pure,ts)))
        delta=[0.]
        for j,r in enumerate(p):
            for k,(op,m,od) in s.pure[j][0].items():
                pick=ts[j][r.index(k)+1]
                drop=ts[j][r.index(k+50)+1]
                delta.extend([pick-op,drop-od,drop-pick-3-m])
        v['delay']=max(delta)
        check(v['km']<=ref['km']+1e-7 and v['extra']<ref['extra'],'guard')
        validate(s,dict(baseline,limits={str(k):x for k,x in limits.items()}),json.loads(json.dumps(v)),additional)
        evidence.append(dict(metric=metric,**v))
    return sample,evidence

def main(out):
    history=list(outcomes())
    diag=read(OLD/'sensitivity_a/plans.json')
    records=collect('guard_a')
    summary=[]
    plans=[]
    for s,r,_ in inputs():
        ref=records[s.i,'separate',1,0]
        if records[s.i,'shared',0,5]['extra']==ref['extra']:continue
        row,v=frontier(s,r,ref,additions(s,history,diag,'expanded')+r['cargo'])
        summary.append(row)
        plans+=v
        print(row,flush=True)
        time.sleep(.2)
    table(out/'summary.csv',summary)
    write(out/'witnesses.json',plans)
if __name__=='__main__':
    main(outdir(sys.argv[1]))
