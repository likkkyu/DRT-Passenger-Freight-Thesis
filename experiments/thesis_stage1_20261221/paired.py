"""Postprocess only complete, version-matched outputs from stage1.py compare."""
import argparse
import json
from pathlib import Path
import random
from statistics import mean
from model import require
from protocol import PHASE, historical, selection, save, preserves_coverage
from stage1 import sources


def contrasts(a,b,draws=2000,seed=713040002):
    require([r['id'] for r in a]==[r['id'] for r in b] and len(a)>=2,'different samples or too few')
    rng=random.Random(seed)
    fields=('pax','cargo','cargo_ontime','trips','energy_kwh','cargo_late_min')
    delta={k:[x[k]-y[k] for x,y in zip(a,b)] for k in fields}
    delta['total']=[x+y for x,y in zip(delta['pax'],delta['cargo'])]
    out={k:[] for k in delta}
    n=len(a)
    for _ in range(draws):
        indices=rng.choices(range(n),k=n)
        for k,d in delta.items():
            out[k].append(sum(d[i] for i in indices)/n)
    def summary(k):
        d=sorted(out[k])
        return dict(mean=mean(delta[k]),lower=d[int(.025*(draws-1))],upper=d[int(.975*(draws-1))],
                    negative=sum(v<0 for v in delta[k]),positive=sum(v>0 for v in delta[k]))
    return {k:summary(k) for k in delta}


def compare(path):
    def read(name):
        return json.loads((path/f'{name}.json').read_text())
    meta=read('manifest')
    require(meta['options']['mode']=='compare' and meta['version']==PHASE and meta['sources']==sources(),
            'incompatible comparison')
    n=meta['scenario']['n']
    epochs={100:(10,9),200:(6,7)}[n]
    ids=read('splits')['development']
    require(len(ids)==meta['options']['cases'],'incomplete')
    for ep in epochs:
        require(read(f'source_{ep}')==historical(n,ep),'checkpoint identity')
    base=f'e{epochs[0]}'
    labels=(base,f'e{epochs[1]}','NN','TW')
    records={k:read(k)['rows'] for k in labels}
    for r in records.values():
        selection(r,ids,meta['scenario']['priority'])
    totals={k:{f:sum(r[f] for r in rows) for f in ('pax','cargo','cargo_ontime')} for k,rows in records.items()}
    return dict(direction='alternative minus frozen service model',n=n,baseline=base,cases=len(ids),
                seed=713040002,draws=2000,comparisons={k:dict(
                nonregression=preserves_coverage(totals[base],totals[k]),
                deltas=contrasts(records[k],records[base])) for k in labels[1:]})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment',type=Path)
    folder=parser.parse_args().experiment
    save(folder/'paired.json',compare(folder))
