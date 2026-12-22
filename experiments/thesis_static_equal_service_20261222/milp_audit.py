"""Independent set-partition check of minimum extra trip count and maximum H.
One column per vehicle-chain option, one per freight route. No calls to either
exact cover recursion, forward timing feasibility or primary bank generation."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import itertools,heapq,time,warnings
from common import *
from verify_schedules import earliest,leg,connections
import numpy as np
import scipy
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import csc_matrix

def cargo_columns(s,bank,limits):
    x=s.e.s
    best={}
    seen=set()
    for r in bank:
        pool=sorted(set(r)&limits.keys())
        for n in range(4,len(pool)+1):
            for g in itertools.combinations(pool,n):
                nodes=set(g)|{k+50 for k in g}
                path=tuple(v for v in r if v in nodes)
                if path in seen:continue
                seen.add(path)
                t=earliest(x,path)
                if t[-1]-t[0]>180+1e-8 or t[-1]>960+1e-8:continue
                load=0
                active=0
                for idx,k in enumerate(path,1):
                    load+=round(x['demand_cargo'][k-1]*20)
                    active+=1 if k<=50 else -1
                    cap=x['time_windows'][k-1][1]*60+(limits[k-50] if k>50 else 0.)
                    if t[idx]>cap+1e-8 or active>6 or load>20:break
                else:
                    km=sum(leg(x,a,b) for a,b in zip((0,*path),(*path,0)))
                    best[g]=min(best.get(g,math.inf),km)
    return best

def connection_groups(s):
    times=[earliest(s.e.s,r) for r in s.original]
    links=connections(times)
    successor=dict(links)
    groups=[]
    for root in sorted(set(range(s.k))-{b for a,b in links}):
        path=[root]
        while path[-1] in successor:path.append(successor[path[-1]])
        groups.append(path)
    return times,groups

def timetable(s,chain,choice,pure,limit,fixed):
    # Compute latest feasible service times by following the vehicle backwards.
    # Reverse propagation of ride and duration bounds can require more passes.
    x=s.e.s
    release=960.
    for j,r in reversed(list(zip(chain,choice))):
        lo=[pure[j][0] if fixed else 600.]
        hi=[pure[j][0] if fixed else 960.]
        travel=[]
        u=0
        pair=[]
        for a in r:
            l,h=x['time_windows'][a-1]
            k=(a-1)%50+1
            low=l*60
            high=h*60
            if x['node_type'][a-1]:
                pri=pure[j][s.original[j].index(a)+1]
                high=min(high,pri+limit)
                if a<=50:
                    low=max(low,pri)
                else:
                    pick=pure[j][s.original[j].index(k)+1]
                    ride_bound=min(73.,33+leg(x,k,a)*2.4,pri-pick+limit)
                    pair.append((r.index(k)+1,len(lo),ride_bound))
            lo.append(low)
            hi.append(high)
            travel.append(leg(x,u,a)*2.4+(3. if u else 0.))
            u=a
        lo.append(600.)
        hi.append(release)
        travel.append(3+leg(x,u,0)*2.4)
        pair.append((0,len(hi)-1,180.))
        for _ in range(len(hi)+1):
            prev=hi[:]
            for k in reversed(range(len(travel))):
                hi[k]=min(hi[k],hi[k+1]-travel[k])
            for a,b,t in pair:
                hi[b]=min(hi[b],hi[a]+t)
            if any(u>v+1e-8 for u,v in zip(lo,hi)):return False
            if all(abs(a-b)<1e-10 for a,b in zip(prev,hi)):break
        else:return False
        release=hi[0]-5
    return True

def chain_columns(s,chain,pure,limits,limit,fixed):
    x=s.e.s
    cols={}
    for combo in itertools.product(*(s.b['groups'][j] for j in chain)):
        g=tuple(sorted(v for r in combo for v in r if v in s.goods))
        if len(set(g))!=len(g) or not set(g)<=limits.keys():continue
        km=sum(leg(x,a,b) for r in combo for a,b in zip((0,*r),(*r,0)))
        if km>=cols.get(g,math.inf):continue
        if timetable(s,chain,combo,pure,limit,fixed):cols[g]=km
    check(() in cols,'missing empty option')
    return cols

def independent_mip(s,limits,freight,cap,mode,fixed,t,expected):
    times,chains=connection_groups(s)
    p=len(chains)
    row={m:p+j for j,m in enumerate(sorted(limits))}
    cols=[]
    for j,chain in enumerate(chains):
        options=chain_columns(s,chain,times,limits,t,fixed) if mode=='shared' else {
            ():sum(leg(s.e.s,a,b) for i in chain for a,b in zip([0]+s.original[i],s.original[i]+[0]))}
        for goods,d in options.items():
            cols.append((j,goods,d))
    cols.extend((None,g,d) for g,d in freight.items())
    n=len(cols)
    q=p+len(row)
    a=np.zeros((q+2,n))
    obj=np.zeros(n)
    coef=len(row)+1
    for k,(j,g,d) in enumerate(cols):
        if j is not None:
            a[j,k]=1
            obj[k]=-len(g)
        else:
            a[q,k]=1
            obj[k]=coef
        for v in g:a[row[v],k]=1
        a[q+1,k]=d
    b=np.array([1.]*q+[9-s.k,cap+1e-8])
    lo=np.array([1.]*q+[0.,0.])
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Unrecognized options detected.*threads.*')
        z=milp(obj,integrality=np.ones(n),bounds=Bounds(0,1),constraints=LinearConstraint(csc_matrix(a),lo,b),
            options=dict(threads=1,mip_rel_gap=0.,time_limit=5.,presolve=True))
    target=expected['extra']*coef-expected['shared']
    answer=None
    km=None
    if z.x is not None:
        x=np.rint(z.x)
        y=a@x
        check(np.all(np.abs(z.x-x)<=1e-5) and np.all(y>=lo-1e-7) and np.all(y<=b+1e-7),'numerical feasibility',s.i)
        answer=round(float(obj@x))
        km=float(y[-1])
    if z.status==0:check(answer==target,'optimum mismatch',s.i,mode,fixed,t,answer,target)
    else:check(z.status==1,'unexpected solver status',s.i,z.message)
    return dict(i=s.i,mode=mode,fixed=fixed,limit=t,columns=n,expected=target,actual=answer,
        bound=z.mip_dual_bound,status=z.status,km=km,expected_extra=expected['extra'],expected_H=expected['shared'])

def main(out,start,end):
    src=P/'guard_a/paths.jsonl'
    check(sha(src)=='ef34632fb6921aac4a648bb1025d1928dcb27dfb1fa2013cdcd213e2c25bfecf','guard evidence')
    records=list(map(json.loads,src.read_text().splitlines()))
    hist=[read(L/f'result_{j}.json') for j in SEEDS]
    extra=read(OLD/'sensitivity_a/plans.json')
    base=read(P/'lock_b/baseline.json')
    results=[]
    for s in sealed():
        i=s.i
        if not start<=i<end:continue
        separate=records[10*i+1]
        bank=s.b['extra']+base[i]['cargo']
        for file in hist:
            for w in file[i].values():bank.extend(w['routes'][s.k:])
        for v in extra:
            if v['i']==i and v['strict']=='ok':bank.extend(v['routes'][s.k:])
        limits={}
        for path in separate['cargo']:
            t=earliest(s.e.s,path)
            for h,a in enumerate(path,1):
                if a>50:limits[a-50]=max(0.,t[h]-s.e.s['time_windows'][a-1][1]*60)
        freight=cargo_columns(s,bank,limits)
        for r in records[10*i+1:10*i+10]:
            z=independent_mip(s,limits,freight,separate['km'],r['mode'],r['fixed'],r['limit'],r)
            results.append(z)
            if z['status']!=0:print('time limit',z,flush=True)
        if i%8==7:print(i,len(results),flush=True)
        time.sleep(.3)
    table(out/'milp.csv',results)
    print('optimal',sum(r['status']==0 for r in results),'of',len(results),scipy.__version__)

if __name__=='__main__':
    main(outdir(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
