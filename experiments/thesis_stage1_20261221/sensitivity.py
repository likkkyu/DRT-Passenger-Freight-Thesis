"""Fixed menu of archived, strictly replayed N50 validation solutions. No model calls."""
import csv
from dataclasses import replace
from itertools import combinations
import json
import os
import statistics
import time
from model import Scenario, evaluate, legacy, score, require
from protocol import D, sha, save

L = D.parent/'thesis_static_lab_20261221'
spec = Scenario(50,9)


def run():
    for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
        os.environ[k]='1'
    import torch
    torch.set_num_threads(1)
    data=L/'data/validation.pt'
    meta=json.loads((L/'data/manifest.json').read_text())['validation']
    require(meta['sha']==sha(data) and meta['seed']==261221513,'validation mismatch')
    samples=torch.load(data, map_location='cpu', weights_only=True)
    require(len(samples)==32, 'cases')
    old=json.loads((L/'data/profile.json').read_text())
    original=json.loads((D.parent/'evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n50.json').read_text())
    sources={str(p.relative_to(L)):sha(p) for p in (data,L/'data/profile.json')}
    results=[]
    for i,x in enumerate(samples):
        s={k:(v.tolist() if hasattr(v,'tolist') else v) for k,v in x.items()}
        choices=[]
        for p in sorted((L/'validation_raw').glob(f'{i:02d}_*.json')):
            sources[str(p.relative_to(L))]=sha(p)
            raw=json.loads(p.read_text())['raw']
            r=evaluate(s,raw['actions'],spec)
            require(r['pax']==raw['pax'] and r['cargo']==raw['cargo'] and
                    abs(legacy(r,old)-raw['objective'])<1e-6,'score mismatch')
            choices.append(r)
        require(len(choices)==11,'incomplete set')
        results.append(choices)
        time.sleep(.03)
    alternatives={
        'legacy_linear_denom':lambda r:legacy(r,original),
        'legacy_retiered':lambda r:legacy(r,old),
        'unit':lambda r:score(r,spec),
        'only_km_energy':lambda r:score(r,replace(spec,weights=(1,0,0))),
        'only_lateness':lambda r:score(r,replace(spec,weights=(0,1,0))),
        'only_trips':lambda r:score(r,replace(spec,weights=(0,0,1))),
        'ontime_exploratory':lambda r:score(r,replace(spec,tie='ontime')),
        'passenger_first':lambda r:score(r,replace(spec,priority='passenger'))}
    def sign(x):
        return int(x>1e-9)-int(x< -1e-9)
    def diff(a,b):
        return sum(sign(a(u)-a(v))!=sign(b(u)-b(v)) for menu in results for u,v in combinations(menu,2))
    unit=alternatives['unit']
    summary=[]
    for title,func in alternatives.items():
        best=[min(g,key=func) for g in results]
        fewer_pax=[max(x['pax'] for x in g)-b['pax'] for g,b in zip(results,best)]
        summary.append(dict(scenario=title,rank_changes_vs_unit=diff(func,unit),
                    strict_worse_unit_cases=sum(func(min(g,key=unit))-func(min(g,key=func))>1e-9 for g in results),
                    cases_short_of_max_pax=sum(k>0 for k in fewer_pax),
                    **{k:statistics.mean(r[k] for r in best) for k in
                       ('pax','cargo','cargo_ontime','trips','energy_kwh','cargo_late_min')}))
    with (D/'sensitivity_with_ontime.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=summary[0])
        writer.writeheader()
        writer.writerows(summary)
    save(D/'menu_with_ontime.json',dict(hashes=sources,seed=meta['seed'],menus=len(results),
         pairs=sum(len(list(combinations(g,2))) for g in results),
         same_completion_pairs=sum(u['rejected']==v['rejected'] for g in results for u,v in combinations(g,2)),
         legacy_vs_retiered=diff(alternatives['legacy_linear_denom'],alternatives['legacy_retiered'])))
    print(summary[2],summary[-1])


if __name__=='__main__':
    run()
