"""Estimate a trip energy model and observed unit costs; no access to model or job config."""
import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path
import random
from statistics import mean
from protocol import save, sha
from model import require, Invalid

FIELDS = ('km','kg_km','kwh','electricity_yuan','dispatch_increment_yuan')


def fit(rows):
    # OLS at trip level, no intercept: kWh = a * km + b * kg.km
    x,y,z = ([r[k] for r in rows] for k in FIELDS[:3])
    def dot(a,b):
        return math.fsum(i*j for i,j in zip(a,b))
    xx,xy,yy,xz,yz=dot(x,x),dot(x,y),dot(y,y),dot(x,z),dot(y,z)
    delta = xx*yy-xy*xy
    require(delta>1e-12*xx*yy, 'no independent variation in payload: cannot identify slope')
    a,b=(xz*yy-yz*xy)/delta,(xx*yz-xy*xz)/delta
    return dict(kwh_per_km=a,kwh_per_kg_km=b,
                yuan_per_kwh=math.fsum(r['electricity_yuan'] for r in rows)/math.fsum(z),
                yuan_per_dispatch=mean(r['dispatch_increment_yuan'] for r in rows))


def estimate(rows, draws=2000, seed=713040001):
    groups=defaultdict(list)
    hold=[]
    seen=set()
    for r in rows:
        require(r['split'] in ('fit','holdout') and r['block'] and r['trip_key'], 'missing split/id')
        require(r['trip_key'] not in seen, 'duplicate trip')
        seen.add(r['trip_key'])
        require(all(math.isfinite(r[k]) and r[k]>=0 for k in FIELDS) and r['km']>0 and r['kwh']>0,
                'finite nonnegative measurements required')
        require(r['kg_km']<=995*r['km']+1e-6, 'payload outside current vehicle bounds')
        if r['split']=='fit':
            groups[r['block']].append(r)
        else:
            hold.append(r)
    require(len(groups)>=2 and hold and not (set(groups)&{r['block'] for r in hold}), 'split overlap or missing blocks')
    train=[r for g in groups.values() for r in g]
    point=fit(train)
    rng=random.Random(seed)
    draws_ok=[]
    keys=sorted(groups)
    for _ in range(draws):
        try:
            draws_ok.append(fit([r for _ in keys for r in groups[rng.choice(keys)]]))
        except Invalid:
            continue
    interval={}
    for k in point:
        vals=sorted(v[k] for v in draws_ok)
        interval[k]=[vals[int(q*(len(vals)-1))] for q in (.025,.975)] if vals else None
    a,b=point['kwh_per_km'],point['kwh_per_kg_km']
    def mae(u,v):
        return mean(abs(r['kwh']-u*r['km']-v*r['kg_km']) for r in hold)
    return dict(fit_blocks=len(groups),fit_trips=len(train),holdout_trips=len(hold),seed=seed,
                draws=draws,estimable_draws=len(draws_ok),estimates=point,
                descriptive_block_percentiles=interval,
                reference_kg=a/b if a>0 and b>0 else None,
                holdout_mae_kwh=mae(a,b),historical_mae_kwh=mae(.18,.18/10000),
                automatically_adopted=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('csv',type=Path)
    cli.add_argument('output',type=Path)
    opts=cli.parse_args()
    with opts.csv.open(encoding='utf-8-sig',newline='') as file:
        rows=[{**r,**{k:float(r[k]) for k in FIELDS}} for r in csv.DictReader(file)]
    save(opts.output,dict(input_sha=sha(opts.csv),**estimate(rows)))
