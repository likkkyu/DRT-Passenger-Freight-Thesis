"""Audit the cloud model pilots and verify each selected route in the old model."""
import csv
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,CAL,read,config,replay,sha
from scip_selective import scalar_cost
from validate_strengthened import exact,create,csv_save
from scip_selective import SelectiveSCIP

def main(folder):
    records=[]
    for phase in ['scip_strengthened_1221','scip_priority_1221',
                  'scip_tightened_1221','scip_compact_1221']:
        d=folder/phase
        if not d.exists():
            continue
        plan=read(d/'plan.json')
        for file in sorted((d/'raw').glob('*.json')):
            r=read(file)
            assert r['plan']==sha(d/'plan.json')
            n,i=r['n'],r['i']
            sample=read(CAL/f'data_{n}.json')[i]
            assert sample['scenario']==r['scenario']
            cfg=config(n)
            if r['variant']!='priority':
                mark=r['marks'][str(r['cap'])]
                best=r['trace'][mark['index']]
                objective=best['obj']
                stage='full_cost'
                bound=mark['dual']
                status=r['status']
                elapsed=r['elapsed_s'] if 'elapsed_s' in r else r['elapsed']
            else:
                best=r['trace'][-1]
                objective=best['objective']
                stage=best['stage']
                cost_phase=next((p for p in r['phases'] if p['name']=='cost'),{})
                bound=cost_phase.get('dual')
                status=cost_phase.get('state','missing')
                elapsed=r['elapsed']
            assert best['s']<=r['cap']
            audit=replay(sample['sample'],best['actions'],n,cfg['profile'])
            assert audit==best['audit'] and abs(objective-audit['objective'])<.02
            engine=create(SelectiveSCIP,n)
            m=engine.build(exact(sample['sample']))
            # No optimization. Every selected route must also pass the prior MILP.
            assert engine.add_route_start(best['actions'])
            assert abs(m.getSolObjVal(m.getBestSol())-objective)<.02
            m.freeProb()
            gap=None
            if bound is not None and bound>0 and objective>=bound:
                gap=(objective-bound)/bound*100
            records.append(dict(n=n,i=i,mode=r['mode'],variant=r['variant'],cap_s=r['cap'],
                                served=audit['total'],service_pct=100*audit['total']/n,
                                objective=objective,dual=bound,gap_pct=gap,status=status,
                                found_s=best['s'],elapsed_s=elapsed,stage=stage,old_model_feasible=True))
    if records:
        csv_save(folder/'comparison.csv',records)
    print('Verified',len(records),'finished pilot results')
if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
