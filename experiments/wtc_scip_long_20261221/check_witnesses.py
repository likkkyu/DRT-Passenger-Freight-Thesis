"""Offline feasibility check of better recorded routes in the long-run compact MILP."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=Path.cwd().resolve()
sys.path[:0]=[str(ROOT/'scip_1221/libs'),str(ROOT/'experiments/wtc_shared_decoder_20261221')]
from experiment import read,write,sha,config,replay,digest
from strengthened import CompactSCIP
from scip_selective import scalar_cost

def main():
    plan=read(HERE/'plan.json')
    assert sha(HERE/'strengthened.py')==plan['files']['strengthened.py']
    witness=read(HERE/'check_witnesses_input.json')
    result=[]
    for n in (25,50,100,200):
        row=read(HERE/f'data_{n}.json')['development'][0]
        assert row['scenario']==digest(row['sample'])==plan['case_refs'][str(n)]['scenario']
        source=row['sample']
        exact=source.copy()
        for k,cap in [('demand_passenger',15),('demand_cargo',20)]:
            exact[k]=[round(x*cap)/cap for x in source[k]]
        cfg=config(n)
        engine=CompactSCIP(cfg['config'],cfg['profile'],vehicles=(n+5)//6,threads=1,
                           seed=1234,min_completed_per_dispatch=4,feasibility_tolerance=1e-7,verbose=False)
        model=engine.build(exact)
        try:
            costs=[]
            for item in witness[str(n)]:
                assert item['scenario']==row['scenario']
                q=item['actions']
                audit=replay(source,q,n,cfg['profile'])
                score=scalar_cost(exact,q,cfg['config'],cfg['profile'])['objective']
                assert abs(score-audit['objective'])<.02 and abs(score-item['score'])<.02
                accepted=engine.add_route_start(q)
                # A duplicate may not be stored; checkSol is executed either way.
                costs.append(score)
                result.append(dict(n=n,method=item['method'],scenario=row['scenario'],
                                   served=audit['total'],objective=score,feasible=True,stored=accepted,
                                   variables=engine.original_variables,cons=engine.original_constraints))
            value=model.getSolObjVal(model.getBestSol())
            assert abs(value-min(costs))<.02
            assert model.getNNodes()==0
        finally:model.freeProb()
        write(HERE/'check_witnesses_result.json',result)
        print('checked',n,len(result),flush=True)

if __name__=='__main__':main()
