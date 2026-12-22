"""Exploratory, marginal scenario-paired intervals. No generalization across training seeds."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
from report import *
import numpy as np

def main(out):
    vals=[]
    scenarios=[]
    idx=np.random.default_rng(26122264).integers(0,64,size=(10000,64))
    for name in ['equal_a','more_b','guard_a']:
        ds=collect(name)
        for f in (1,0):
            for l in (0,3,5,10):
                def get(mode):
                    return [ds[i,mode,f if mode=='shared' else 1,l if mode=='shared' else 0] for i in range(64)]
                a=get('shared')
                b=get('separate')
                for k in ('extra','shared','peak','ontime','late_min','km','orig_km','extra_km','util','direct_util','co','shifted'):
                    x=np.asarray([q[k]-r[k] for q,r in zip(a,b)],dtype=float)
                    lower,upper=np.quantile(x[idx].mean(axis=1),[.025,.975])
                    vals.append(dict(archive=name,fixed=f,limit=l,metric=k,delta=float(x.mean()),low=lower,high=upper,
                                 pos=int((x>1e-6).sum()),neg=int((x< -1.e-6).sum())))
                for i,(u,v) in enumerate(zip(a,b)):
                    if u['extra']<v['extra']:
                        scenarios.append(dict(archive=name,fixed=f,limit=l,i=i,before=v['extra'],after=u['extra'],
                            km=u['km']-v['km'],orig_km=u['orig_km']-v['orig_km'],extra_km=u['extra_km']-v['extra_km'],
                            shared=u['shared'],peak=u['peak']-v['peak'],util=u['util'],co=u['co'],
                            ontime=u['ontime']-v['ontime'],late_min=u['late_min']-v['late_min'],
                            max_change=u['delay'],shifted=u['shifted']))
    table(out/'intervals.csv',vals)
    table(out/'cases_saved.csv',scenarios)
    print(len(vals),len(scenarios),np.__version__)
if __name__=='__main__':
    main(outdir(sys.argv[1]))
