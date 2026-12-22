from core import *
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
from statistics import fmean
from collections import defaultdict

def numeric(r,skip):
    return {k:float(v) for k,v in r.items() if k not in skip}
def avg(items):
    check(items,'empty')
    return {k:fmean(r[k] for r in items) for k in items[0]}

def group_runs(source,d,out):
    groups=defaultdict(list)
    for r in rows(d/'runs.csv'):
        groups[int(r['n']),int(r['i']),r['method'],r['phase']].append(numeric(r,('n','i','method','rep','phase')))
    index={}
    details=[]
    for (n,i,m,k),rs in groups.items():
        check(len(rs)==(5 if m in ('GA','SA') else 1),'reps')
        a=avg(rs)
        a['remaining']=a['late']-a['gain']
        a['after_minutes']=a['minutes']-a['fewer_minutes']
        a['later_loads']=sum(r['pickup_later']>0 for r in rs)/len(rs)
        a['more_energy']=sum(r['energy_delta']>1.e-8 for r in rs)/len(rs)
        index[n,i,m,k]=a
        details.append(dict(n=n,i=i,method=m,phase=k,**a))
    table(out/'cases.csv',details)
    result=[]
    for n,m,k in sorted({(n,m,k) for n,i,m,k in groups}):
        g=[r for (size,i,method,phase),r in index.items() if (size,method,phase)==(n,m,k)]
        check(len(g)==(32 if source=='dev' else 164 if n==200 else 200),'coverage',n,m,k)
        result.append(dict(n=n,method=m,phase=k,scenes=len(g),any_gain=sum(r['gain']>0 for r in g),
             all_recovered=sum(r['remaining']==0 and r['late']>0 for r in g),**avg(g)))
    table(out/'summary.csv',result)
    boot=[]
    for n in sorted({n for n,i,m,k in groups}):
        arms=sorted({m for z,i,m,k in index if z==n})
        ids=sorted({i for z,i,m,k in index if z==n})
        dist=np.random.default_rng(26122270+n).integers(0,len(ids),(10000,len(ids)))
        def x(m,k,f):
            return np.array([index[n,i,m,k][f] for i in ids])
        def contrast(m,b,phase,field,v):
            lo,hi=np.quantile(v[dist].mean(axis=1),[.025,.975])
            boot.append(dict(n=n,m=m,other=b,phase=phase,field=field,mean=v.mean(),low=lo,high=hi,
                positive=sum(v>1e-7),negative=sum(v< -1e-7),tie=sum(abs(v)<=1e-7)))
        main='DRL' if source=='formal' else 'e7' if n==200 else 'e10'
        for m in arms:
            for k in PHASES:
                contrast(m,'self',k,'gain',x(m,k,'gain'))
                if k!='A':contrast(m,'self',k,'additional',x(m,k,'gain')-x(m,chr(ord(k)-1),'gain'))
                if m!=main:
                    contrast(main,m,k,'on_time_original',x(main,k,'ontime')-x(m,k,'ontime'))
                    contrast(main,m,k,'against_unmodified',x(main,k,'after')-x(m,k,'ontime'))
                    for f in ['after','gain','after_minutes']:
                        contrast(main,m,k,f,x(main,k,f)-x(m,k,f))
    table(out/'ci.csv',boot)
    if source=='formal':
        with (MECH/'strict_a/witnesses.jsonl').open() as f:
            old={(r['n'],r['i']):r['gain'] for r in map(json.loads,f)}
        check(len(old)==180,'old strict cases')
        for (n,i),v in old.items():check(v<=index[n,i,'DRL','A']['gain'],'smaller')
        for r in rows(SRC/'closed/cases.csv'):
            a=index[int(r['n']),int(r['i']),r['method'],'A']
            check(abs(float(r['ontime_cargo'])-a['ontime'])<1e-7 and abs(float(r['cargo_late_min'])-a['minutes'])<1e-7,'baseline')
    agg=defaultdict(list)
    for r in rows(d/'prefix.csv'):
        agg[int(r['n']),r['method']].append(numeric(r,('n','i','method','rep')))
    table(out/'prefix.csv',[dict(n=n,method=m,**avg(v)) for (n,m),v in sorted(agg.items())])
    decomp=defaultdict(list)
    orig={(int(r['n']),int(r['i']),r['baseline']):r for r in rows(SRC/'closed/paired_orders.csv')}
    for r in rows(d/'decomposition.csv'):
        n,i,m=int(r['n']),int(r['i']),r['baseline']
        v=numeric(r,('n','i','baseline'))
        decomp[n,m].append(v)
        if source=='formal':
            ref=orig.pop((n,i,m))
            for k in v.keys()&ref.keys():check(abs(v[k]-float(ref[k]))<1e-7,k)
    check(source!='formal' or not orig,'omissions')
    table(out/'delta.csv',[dict(n=n,baseline=m,**avg(v)) for (n,m),v in sorted(decomp.items())])

if __name__=='__main__':
    folder=P/sys.argv[1]
    group_runs(json.loads((folder/'meta.json').read_text())['source'],folder,output(sys.argv[2]))
