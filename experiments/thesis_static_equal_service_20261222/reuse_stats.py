"""Paired differences for the archived passenger-trip choices, retaining failures."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from report import *
from collections import defaultdict

def paired(out):
    raw=rows(P/'reuse_a/records.csv')
    by=defaultdict(list)
    for r in raw:
        by[int(r['fixed']),int(r['limit']),r['method']].append(r)
    def arr(g,k):
        q=sorted(by[g],key=lambda v:(int(v['i']),int(v['seed'])))
        check([(int(r['i']),int(r['seed'])) for r in q]==[(i,j) for i in range(64) for j in SEEDS],'order')
        return np.array([float(r[k]) for r in q]).reshape(64,3)
    results=[]
    sample=np.random.default_rng(26122265).integers(0,64,(20000,64))
    for f,l,m in sorted(by):
        if m=='deadline':continue
        for k in ('saved','shared','diff_km','util'):
            v=arr((f,l,m),k)-arr((f,l,'deadline'),k)
            y=v.mean(axis=1)
            a,b=np.quantile(y[sample].mean(axis=1),[.025,.975])
            results.append(dict(fixed=f,limit=l,method=m,key=k,difference=y.mean(),low=a,high=b,
                positive=sum(y>1e-6),negative=sum(y< -1.e-6),**{'s'+str(j):x for j,x in zip(SEEDS,v.mean(axis=0))}))
    table(out/'reuse_delta.csv',results)
    print(len(results))
if __name__=='__main__':
    paired(outdir(sys.argv[1]))
