"""Check archived plans against the unpresolved MILP. No optimize calls."""
import sys,csv,copy
from pathlib import Path
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,DEST,read,config,dataset,replay,sha
from scip_selective import SelectiveSCIP,scalar_cost
folder=ROOT/'outputs'/home.name
a=folder/'audit_paused_0715'
src=folder/'paused_0715/raw/25'
n=25
cfg=config(n)
p=cfg['profile']
c=cfg['config']
rows=dataset(n)
batch=sha(DEST/'manifest.json')
def signature(xs):
    parts=[];part=[]
    for x in xs:
        if x==51: continue
        if x:part.append(x)
        else:parts.append(tuple(part));part=[]
    assert not part
    return sorted(parts)
records=[]
for f in sorted(src.glob('*.json')):
    r=read(f);i=r['i']
    assert rows[i]['scenario']==r['scenario']
    records.append(dict(i=i,initial=r['initial']['total'],served=r['audit']['total'],
        same_routes=signature(r['actions'])==signature(r['initial_actions']),improved=r['improved'],
        initial_cost=r['initial']['objective'],final_cost=r['audit']['objective'],
        warm_and_build_s=r['pre_solve_s'],optimization_s=r['solver_clock_s'],found_s=r['found_s'],
        nodes=r['solver']['nodes'],lower=r['solver']['dual_bound'],upper=r['solver']['primal_bound'],
        scip_gap_ratio=r['gap'],gap_over_primal=r['solver']['relative_gap_to_primal'],status=r['solver']['status']))
assert len(records)==52
witnesses=[]
for match in csv.DictReader((a/'matched.csv').open(encoding='utf-8-sig')):
    i=int(match['i'])
    s=rows[i]['sample']
    exact=copy.copy(s)
    for k,cap in [('demand_passenger',15),('demand_cargo',20)]:
        exact[k]=[round(x*cap)/cap for x in s[k]]
    solver=SelectiveSCIP(c,p,vehicles=5,threads=1,seed=1234,min_completed_per_dispatch=4,feasibility_tolerance=1e-7,verbose=False)
    m=solver.build(exact)
    try:
        for method in ['GA','SA','DRL']:
            for j in range(1 if method=='DRL' else 5):
                r=read(DEST/f'raw/25/{i:03d}_{method}_{j}.json')
                assert r['run_id']==batch and r['scenario']==rows[i]['scenario']
                acts=r['best']['actions']
                verified=replay(s,acts,n,p)
                score=scalar_cost(exact,acts,c,p)['objective']
                assert abs(score-verified['objective'])<.02 and abs(score-r['best']['score'])<.02
                # add_route_start calls checkSol(completely=True) and raises on failure.
                # addSol can decline to store a duplicate. We do not solve this model.
                solver.add_route_start(acts)
                witnesses.append(dict(i=i,method=method,rep=j,scip=records[i]['final_cost'],objective=score,
                   lower_cost=score<records[i]['final_cost']-1e-5,total=verified['total'],feasible=True))
        assert m.getNNodes()==0
    finally:m.freeProb()
for name,entries in [('diagnosis',records),('witnesses',witnesses)]:
    with (a/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(entries[0]));w.writeheader();w.writerows(entries)
print(len(witnesses),sum(r['lower_cost'] for r in witnesses),sorted(set(r['i'] for r in witnesses if r['lower_cost'])))
