"""Descriptive fixed-model paired comparisons on complete scenarios only."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[k]='1'
import csv
import json
import sys
from collections import defaultdict
import numpy as np
from verify import HERE, SIZES, REPS, table, check, Inputs, SPLIT

SEED=26122211
B=10000
FIELDS=('total','pax','cargo','ontime_cargo','trips','km','energy','cargo_late_min','J')


def read(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def main(folder):
    records=read(folder/'runs.csv')
    scip=read(folder/'scip.csv')
    inventory=Inputs(folder/'inputs.json')
    snapshot=json.loads((folder/'summary.json').read_bytes())['snapshot']
    for record in scip:
        path=SPLIT/snapshot/'scip_long_1221/formal'/f"{record['n']}_{int(record['i']):03d}.json"
        raw=inventory.read(path)
        check(raw['scenario']==record['scenario'],'SCIP case')
        for field in ('energy','km','cargo_late_min'):
            record[field]=raw['trace'][-1]['audit'][field]
    check(not any(int(r['no_submit']) or r['reference']=='MISMATCH' for r in records),
          'resolve undelivered or unmatched records before aggregation')
    by_case=defaultdict(lambda:defaultdict(list))
    for row in records+scip:
        by_case[int(row['n']),int(row['i'])][row['method'] if 'method' in row else 'SCIP'].append(row)
    averages=[]
    cases=[]
    comparisons=[]
    run_counts=[]
    for n in SIZES:
        methods=list(REPS)
        for m in methods:
            group=[r for r in records if int(r['n'])==n and r['method']==m]
            if not group:
                continue
            for device in sorted({r['device'] for r in group}):
                g=[r for r in group if r['device']==device]
                target={'DRL':1,'GA':92,'SA':101}[m]
                mu=lambda k:np.mean([float(r[k]) for r in g])
                run_counts.append(dict(n=n,device=device,method=m,runs=len(g),
                  candidate_target=target,reached=sum(int(r['eligible'])>=target for r in g),
                  mean_candidates=mu('eligible'),mean_unique=mu('unique'),mean_wall_s=mu('elapsed_s'),
                  mean_submit_s=mu('submit_s'),overdue_excluded=sum(int(r['late']) for r in g),
                  mean_half_to_full_pp=(mu('total')-mu('half_total'))*100/n if all(r['half_total'] for r in g) else ''))
        ready=[i for i in range(200) if all(len(by_case[n,i][m])==REPS[m] for m in REPS)]
        subsets={'main':ready,'with_scip':[i for i in ready if by_case[n,i].get('SCIP')]}
        if n==200:
            for device in ['mac','old','new']:
                subsets[device]=[i for i in ready if by_case[n,i]['DRL'][0]['device']==device]
            if 52 in ready:
                subsets['exclude_052']=[i for i in ready if i!=52]
        if n==25:
            subsets['exclude_4_flagged']=[i for i in ready if i not in (67,74,163,164)]
        for cohort,idx in subsets.items():
            if not idx:continue
            labels=methods+(['SCIP'] if cohort=='with_scip' else [])
            x=np.empty((len(idx),len(labels),len(FIELDS)))
            for j,i in enumerate(idx):
                g=by_case[n,i]
                check(len({r['scenario'] for m in labels for r in g[m]})==1,'unmatched case')
                check(len({r['device'] for m in methods for r in g[m]})==1,'split across primary devices')
                for k,m in enumerate(labels):
                    x[j,k]=np.mean([[float(r[f]) for f in FIELDS] for r in g[m]],axis=0)
                    if cohort=='main':
                        cases.append(dict(n=n,i=i,device=g[m][0]['device'],method=m,
                          scenario=g[m][0]['scenario'],**dict(zip(FIELDS,x[j,k]))))
            for k,m in enumerate(labels):
                a=x[:,k].mean(axis=0)
                averages.append(dict(n=n,cohort=cohort,cases=len(idx),method=m,
                   service_pct=100*a[0]/n,**dict(zip(FIELDS,a))))
            if len(idx)<2:continue
            diff=x[:,0:1]-x[:,1:]
            rng=np.random.default_rng(SEED+n)
            # Each bootstrap sample retains the DRL, GA, SA and possible SCIP vector for every case.
            boot=[]
            for start in range(0,B,250):
                draw=rng.integers(0,len(idx),size=(min(B-start,250),len(idx)))
                boot.append(diff[draw].mean(axis=1))
            ci=np.quantile(np.concatenate(boot),[.025,.975],axis=0,method='linear')
            for k,m in enumerate(labels[1:]):
                for j,f in enumerate(FIELDS):
                    d=diff[:,k,j]
                    comparisons.append(dict(n=n,cohort=cohort,cases=len(idx),baseline=m,field=f,
                        drl_minus_baseline=d.mean(),lower=ci[0,k,j],upper=ci[1,k,j],
                        positive=int((d>1e-8).sum()),negative=int((d< -1e-8).sum()),
                        tie=int((abs(d)<=1e-8).sum()),draws=B,seed=SEED+n))
    for name,result in [('cases',cases),('comparison',comparisons),('averages',averages),('timing',run_counts)]:
        table(folder/(name+'.csv'),result)
    print('numpy',np.__version__,len(cases),'case-method means',len(comparisons),'paired contrasts')

if __name__=='__main__':
    main(HERE/sys.argv[1])

