"""Verify archived route feasibility and compare the original/strengthened LPs."""
import csv
import sys
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,DEST,CAL,read,config,dataset,replay,sha,verify_inputs
from scip_selective import SelectiveSCIP, scalar_cost
from strengthened import StrengthenedSCIP

def exact(sample):
    s=sample.copy()
    for key,cap in [('demand_passenger',15),('demand_cargo',20)]:
        s[key]=[round(x*cap)/cap for x in sample[key]]
        assert max(abs(x-y) for x,y in zip(s[key],sample[key]))<1e-7
    return s

def create(cls,n,limit=45,verbose=False):
    cfg=config(n)
    return cls(cfg['config'],cfg['profile'],vehicles=(n+5)//6,time_limit=limit,
               threads=1,seed=1234,verbose=verbose,min_completed_per_dispatch=4,
               feasibility_tolerance=1e-7)

def csv_save(path,records):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader();w.writerows(records)

def verify_routes(out, cls=StrengthenedSCIP):
    previous=ROOT/'outputs/wtc_scip_20261221/alignment_20261221_2/route_check.csv'
    prior=list(csv.DictReader(previous.open(encoding='utf-8-sig')))
    groups={}
    for item in prior:
        groups.setdefault((item['cohort'],int(item['n']),int(item['i'])),[]).append(item)
    rows={n:dataset(n) for n in [25,50]}
    dev={n:read(CAL/f'data_{n}.json') for n in [25,50]}
    results=[]
    for (cohort,n,i),items in groups.items():
        row=(dev if cohort=='development' else rows)[n][i]
        cfg=config(n); sample=row['sample']
        engine=create(cls,n)
        m=engine.build(exact(sample))
        try:
            fallback=[2*n+1]*n
            assert engine.add_route_start(fallback)
            costs=[]
            for item in items:
                method=item['method'];r=int(item['repeat'])
                file=CAL/'raw'/str(n)/f'{i}_{method}.json' if cohort=='development' else DEST/'raw'/str(n)/f'{i:03d}_{method}_{r}.json'
                rec=read(file)
                assert rec['scenario']==row['scenario']==item['scenario']
                route=rec['best']['actions']
                audit=replay(sample,route,n,cfg['profile'])
                assert audit==rec['best']['audit']
                score=scalar_cost(exact(sample),route,cfg['config'],cfg['profile'])['objective']
                assert abs(score-float(item['objective']))<.02
                engine.add_route_start(route) # full original constraints of new model
                costs.append(score)
                results.append(dict(cohort=cohort,n=n,i=i,method=method,repeat=r,
                                    scenario=row['scenario'],served=audit['total'],objective=score,feasible=True))
            incumbent=m.getSolObjVal(m.getBestSol())
            assert abs(incumbent-min(costs+[n*cfg['config']['ALPHA_REJECT']]))<.02
        finally:
            m.freeProb()
        csv_save(out/'route_check.csv',results)
        print('verified',cohort,n,i,len(items),flush=True)
    assert len(results)==len(prior)==230

def lp_comparison(out):
    records=[]
    for n in (25,50):
        row=read(CAL/f'data_{n}.json')[0]
        for cls in (SelectiveSCIP,StrengthenedSCIP):
            engine=create(cls,n)
            model=engine.build(exact(row['sample']))
            record=dict(n=n,model=cls.__name__,scenario=row['scenario'],arcs=len(engine.x),
                        vars=engine.original_variables,cons=engine.original_constraints,build_s=engine.build_seconds)
            model.relax()
            begin=time.monotonic()
            model.optimize()
            status=str(model.getStatus())
            record.update(elapsed_s=time.monotonic()-begin,status=status,lp_obj='',reject='',frac_arcs='',trips='')
            if status=='optimal':
                sol=model.getBestSol()
                record.update(lp_obj=model.getSolObjVal(sol),
                              reject=n-sum(model.getSolVal(sol,v) for v in engine.z.values()),
                              frac_arcs=sum(1e-6<model.getSolVal(sol,v)<1-1e-6 for v in engine.x.values()),
                              trips=sum(model.getSolVal(sol,v) for (i,j),v in engine.x.items() if i==0))
            model.freeProb()
            records.append(record)
            csv_save(out/'lp_comparison.csv',records)
            print(record,flush=True)

if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    out.mkdir(parents=True,exist_ok=False)
    spec=read(ROOT/'outputs/wtc_scip_20261221/spec.json')
    assert verify_inputs()==spec['inputs'] and all(sha(ROOT/k)==v for k,v in spec['sources'].items())
    verify_routes(out)
    lp_comparison(out)
