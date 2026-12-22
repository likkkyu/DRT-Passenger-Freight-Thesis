from core import *
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from collections import defaultdict

def report(src,out):
    results=[]
    groups=defaultdict(list)
    for v in rows(P/(src+'_join')/'runs.csv'):
        groups[v['phase'],v['method'],int(v['i'])].append(v)
    for phase in ('D','B'):
        primary='DRL' if src=='formal' else 'e7'
        ids=sorted(i for k,m,i in groups if k==phase and m==primary)
        sample=np.random.default_rng(26122470).integers(0,len(ids),(10000,len(ids)))
        def vals(m,f):
            check(all(len(groups[phase,m,i])==(5 if m in ('GA','SA') else 1) for i in ids),'coverage')
            return np.array([np.mean([float(r[f]) for r in groups[phase,m,i]]) for i in ids])
        def write(m,f,v):
            l,h=np.quantile(v[sample].mean(axis=1),[.025,.975])
            results.append(dict(phase=phase,primary=primary,comparison=m,field=f,cases=len(ids),
                delta=v.mean(),lower=l,upper=h,positive=sum(v>1e-7),negative=sum(v< -1e-7)))
        for f in ('gain','extra','km','minutes'):write('original',f,vals(primary,f))
        for alt in sorted({m for k,m,i in groups}-{primary}):
            write(alt,'after',vals(primary,'after')-vals(alt,'after'))
    table(out/'paired.csv',results)
if __name__=='__main__':report(sys.argv[1],output(sys.argv[2]))
