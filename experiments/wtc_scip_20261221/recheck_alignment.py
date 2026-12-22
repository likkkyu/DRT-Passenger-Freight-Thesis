"""Offline route feasibility and LP examination of the frozen SCIP model."""
import csv
import sys
import time
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,DEST,CAL,read,config,dataset,replay,sha,verify_inputs
from scip_selective import SelectiveSCIP,scalar_cost
from pyscipopt import SCIP_PARAMSETTING

out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=False)
spec=read(ROOT/'outputs/wtc_scip_20261221/spec.json')
assert verify_inputs()==spec['inputs']
assert all(sha(ROOT/k)==v for k,v in spec['sources'].items())
old=ROOT/'outputs/wtc_scip_20261221/paused_0715/raw/25'
formal=read(DEST/'manifest.json')
assert sha(DEST/'manifest.json')==spec['batch']
details=[]
diagnosis=[]
def save(name,rows):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)
def exact(sample):
    data=sample.copy()
    for key,cap in [('demand_passenger',15),('demand_cargo',20)]:
        data[key]=[round(x*cap)/cap for x in sample[key]]
        assert max(abs(x-y) for x,y in zip(data[key],sample[key]))<1e-7
    return data
def solver(n):
    cfg=config(n)
    return SelectiveSCIP(cfg['config'],cfg['profile'],vehicles=(n+5)//6,time_limit=20,
        threads=1,seed=1234,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-7)
def check(row,records,baseline,cohort):
    n,i=row['n'],row['i']
    s=row['sample']; cfg=config(n)
    engine=solver(n);model=engine.build(exact(s))
    try:
        for rec in records:
            assert row['scenario']==rec['scenario']
            acts=rec['best']['actions']
            audited=replay(s,acts,n,cfg['profile'])
            assert audited==rec['best']['audit']
            score=scalar_cost(exact(s),acts,cfg['config'],cfg['profile'])['objective']
            assert abs(score-audited['objective'])<.02 and abs(score-rec['best']['score'])<.02
            engine.add_route_start(acts) # checkSol checks every original constraint
            details.append(dict(cohort=cohort,n=n,i=i,method=rec['method'],repeat=rec['repeat'],scenario=row['scenario'],served=audited['total'],
                objective=score,scip_served=baseline['audit']['total'] if baseline else '',
                scip_objective=baseline['audit']['objective'] if baseline else '',
                feasible=True))
        assert model.getNNodes()==0
    finally:model.freeProb()
    save('route_check.csv',details)
    print('checked',cohort,n,i,len(records),flush=True)
def raw_lp(row):
    n,i=row['n'],row['i']
    engine=solver(n);m=engine.build(exact(row['sample']))
    v=engine.original_variables;c=engine.original_constraints
    arcs=len(engine.x);assign=len(engine.variables['route_assignment'])
    binary=sum(x.vtype()=='BINARY' for x in m.getVars())
    m.relax()
    m.setPresolve(SCIP_PARAMSETTING.OFF)
    m.setRealParam('limits/time',25.)
    begin=time.monotonic();m.optimize();elapsed=time.monotonic()-begin
    status=str(m.getStatus())
    # A time-limited LP may expose a solver solution object without a
    # certified feasible optimum. Do not report its values as LP evidence.
    stats = dict(lp_obj='',lp_reject='',fractional_accept='',frac_arcs='',lp_trips='')
    if status=='optimal':
        sol=m.getBestSol()
        assert sol is not None
        z=[m.getSolVal(sol,x) for x in engine.z.values()]
        x=[m.getSolVal(sol,x) for x in engine.x.values()]
        start=sum(m.getSolVal(sol,var) for (a,b),var in engine.x.items() if a==0)
        stats.update(lp_obj=m.getSolObjVal(sol),lp_reject=n-sum(z),
              fractional_accept=sum(1e-6<t<1-1e-6 for t in z),
              frac_arcs=sum(1e-6<t<1-1e-6 for t in x),lp_trips=start)
    diagnosis.append(dict(n=n,i=i,scenario=row['scenario'],vars=v,cons=c,arcs=arcs,binary=binary,route_assignment=assign,
         lp_status=status,**stats,elapsed_s=elapsed))
    m.freeProb()
    save('lp_relaxation.csv',diagnosis)
    print(diagnosis[-1],flush=True)
# All same-scenario finished route records in the archived 25-order SCIP cohort.
for row in dataset(25)[:52]:
    i=row['i'];baseline=read(old/f'{i:03d}.json')
    assert baseline['scenario']==row['scenario']
    recs=[]
    for method,repeats in [('GA',5),('SA',5),('DRL',1)]:
        for r in range(repeats):
            path=DEST/'raw/25'/f'{i:03d}_{method}_{r}.json'
            if path.exists():
                item=read(path)
                assert item['run_id']==spec['batch'] and not item['development']
                recs.append(item)
    if recs:check(row,recs,baseline,'formal')
# Fixed independent pilot cases, on each size of the current timing test.
for n in [25,50]:
    for row in read(CAL/f'data_{n}.json'):
        recs=[read(CAL/'raw'/str(n)/f"{row['i']}_{m}.json") for m in ('GA','SA','DRL')]
        check(row,recs,None,'development')
# Diagnose the original linear relaxation on a predetermined development case at each size.
for n in [25,50]:
    raw_lp(read(CAL/f'data_{n}.json')[0])
print('Finished',len(details),Counter((r['cohort'],r['n']) for r in details))
