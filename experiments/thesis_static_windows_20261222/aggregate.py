from score import *
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

def average(g,skip):
    return {k:fmean(float(r[k]) for r in g) for k in g[0] if k not in skip}
def summarized(d,out):
    g=defaultdict(list)
    for row in rows(d/'runs.csv'):g[int(row['n']),int(row['i']),row['model']].append(row)
    avg={}
    summary=[]
    scenarios=[]
    formal=(d/'ranks.csv').exists()
    for key,v in g.items():
        n,i,m=key
        check(len(v)==(5 if m in ('GA','SA') else 1),'reps')
        t=average(v,['n','i','model','rep'])
        avg[key]=t
        scenarios.append(dict(n=n,i=i,model=m,**t))
    table(out/'cases.csv',scenarios)
    if formal:
        rs=defaultdict(list)
        for r in rows(d/'ranks.csv'):rs[int(r['n']),r['model']].append(r)
        table(out/'rerank.csv',[dict(n=n,model=m,scenes=len(v),
            **{k:sum(float(r[k]) for r in v) for k in v[0] if k not in ('i','n','model')}) for (n,m),v in sorted(rs.items())])
        for r in rows(C/'closed/cases.csv'):
            t=avg[int(r['n']),int(r['i']),r['method']]
            for k,j in [('J','J'),('cargo_late_min','total_late'),('ontime_cargo','hit60'),('cargo','served')]:
                check(abs(float(r[k])-t[j])<1e-6,'reconcile',k)
    ci=[]
    for n in sorted({n for n,i,m in avg}):
        primary='DRL' if formal else 'e10' if n==100 else 'e7'
        ids=sorted(i for z,i,m in avg if z==n and m==primary)
        sample=np.random.default_rng(26122280+n).integers(0,len(ids),(10000,len(ids)))
        def arr(m,f):return np.asarray([avg[n,i,m][f] for i in ids])
        def write(m,f,v):
            a,b=np.quantile(v[sample].mean(1),[.025,.975])
            ci.append(dict(n=n,first=primary,second=m,field=f,delta=v.mean(),low=a,high=b,
                positive=sum(v>1e-7),negative=sum(v< -1e-7),ties=sum(abs(v)<=1e-7)))
        for m in sorted({m for z,i,m in avg if z==n}):
            v=[avg[n,i,m] for i in ids]
            s=average(v,[])
            a=[r for i in ids for r in g[n,i,m]]
            for f in ('hit0','hit30','hit60','hit90','hit360','done_by','within_60_pick'):
                s['pct_'+f]=100*s[f]/s['demand']
                if m!=primary:write(m,f,arr(primary,f)-arr(m,f))
            s['ratio_per']=s['legacy']/s['per'] if s['per'] else None
            s['ratio_linear']=s['legacy']/s['linear'] if s['linear'] else None
            summary.append(dict(n=n,method=m,cases=len(ids),runs=len(a),
               **{k+'_count':sum(int(r[k]) for r in a) for k in ('overcharged','run_tier3','no_order_tier3','clean60','clean90','near_boundary')},
               **s))
            if m!=primary:
                for f in ('total_late','over30','over60','legacy','per','linear','J','J_order','clean60','clean90'):
                    write(m,f,arr(primary,f)-arr(m,f))
            else:
                for f in ('hit0','hit30','hit90','hit360','done_by','within_60_pick'):
                    write('vs_original',f,arr(m,f)-arr(m,'hit60'))
    table(out/'totals.csv',summary)
    table(out/'ci.csv',ci)
if __name__=='__main__':summarized(D/sys.argv[1],output(sys.argv[2]))
