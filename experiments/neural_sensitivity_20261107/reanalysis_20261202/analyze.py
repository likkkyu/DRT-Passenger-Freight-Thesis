"""Reanalyse frozen N50 sensitivity outcomes at the paired scenario level."""
from pathlib import Path
import csv
import hashlib
import json
import platform
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'grid_formal_20261123'
BOOTSTRAPS = 100000
BOOTSTRAP_SEED = 20261202
PIPELINES = [('neural','raw'),('neural','hybrid'),('insertion','raw'),('insertion','hybrid')]
METRICS = ['service_rate','passenger_service','cargo_service','dispatches','cap_hit']
CONTRASTS = [
    ('cap_6_to_9', (60,6), (60,9), '派遣上限6→9趟'),
    ('cap_9_to_12', (60,9), (60,12), '派遣上限9→12趟'),
    ('ratio_30_to_90', (30,9), (90,9), '乘客生成概率30%→90%'),
]

def write_csv(name, records):
    with (HERE/name).open('w', newline='', encoding='utf-8-sig') as handle:
        out = csv.DictWriter(handle, fieldnames=list(records[0]))
        out.writeheader()
        out.writerows(records)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

protocol = json.loads((SOURCE/'protocol.json').read_text())
provenance = json.loads((SOURCE/'analysis/provenance.json').read_text())
raw_path = SOURCE/'analysis/instance_results.csv'
assert sha(raw_path) == provenance['sha256']['instance_results.csv']
assert protocol['orders'] == 50 and protocol['hard_minimum_per_trip'] == 4
assert protocol['lns_seconds'] == .5
with raw_path.open(encoding='utf-8-sig') as handle:
    rows = list(csv.DictReader(handle))
seeds = list(protocol['instance_seeds'])
cells = [tuple(cell) for cell in protocol['cells']]
training_seeds = {str(model['seed']) for model in protocol['models']}
assert len(seeds) == len(set(seeds)) == 32
assert len(cells) == len(set(cells)) == 13
assert len(training_seeds) == 3
assert len(rows) == 13*32*4*2 == 3328
records = {}
for row in rows:
    key = (int(row['ratio']),int(row['cap']),int(row['instance_seed']),row['method'],row['phase'],row['training_seed'])
    assert key not in records
    records[key] = row
    for k in ['served','passenger_served','cargo_served','passenger_total','cargo_total','dispatches','cap_hit']:
        row[k] = int(row[k])
    assert row['passenger_total']+row['cargo_total'] == 50
    assert row['passenger_served']+row['cargo_served'] == row['served']
    assert 0 <= row['passenger_served'] <= row['passenger_total']
    assert 0 <= row['cargo_served'] <= row['cargo_total']
    assert row['cap_hit'] == int(row['dispatches']==int(row['cap']))
    assert 0 <= row['dispatches'] <= int(row['cap'])
# Resource slice must retain byte-identical scenario signatures.
baseline = (SOURCE/'p60_k9/input_signatures.json').read_bytes()
for cap in range(6,13):
    assert (SOURCE/f'p60_k{cap}/input_signatures.json').read_bytes() == baseline
    assert sha(SOURCE/f'p60_k{cap}/scenarios.pt') == sha(SOURCE/'p60_k9/scenarios.pt')

rng = np.random.default_rng(BOOTSTRAP_SEED)
indices = rng.integers(0,len(seeds),size=(BOOTSTRAPS,len(seeds)),dtype=np.int32)
weights = np.array([np.bincount(row,minlength=len(seeds)) for row in indices],dtype=np.float64)/len(seeds)
del indices
vectors = {}
instance_table = []
for cell in cells:
    ratio,cap = cell
    for method,phase in PIPELINES:
        expected = training_seeds if method=='neural' else {''}
        observations=[]
        for seed in seeds:
            group=[records[(ratio,cap,seed,method,phase,t)] for t in sorted(expected)]
            assert len({(r['passenger_total'],r['cargo_total']) for r in group})==1
            values={k:float(np.mean([r[k] for r in group])) for k in ['served','passenger_served','cargo_served','dispatches','cap_hit']}
            values.update(passenger_total=group[0]['passenger_total'],cargo_total=group[0]['cargo_total'])
            observations.append(values)
            instance_table.append(dict(ratio=ratio,cap=cap,instance_seed=seed,method=method,phase=phase,**values))
        for metric in METRICS:
            if metric=='service_rate':
                values = np.array([o['served']*2 for o in observations])
                estimate,dist = float(values.mean()), weights@values
            elif metric in ['passenger_service','cargo_service']:
                kind=metric.split('_')[0]
                num=np.array([o[kind+'_served'] for o in observations])
                den=np.array([o[kind+'_total'] for o in observations],dtype=float)
                assert den.sum()>0 and np.all(weights@den>0)
                estimate=float(100*num.sum()/den.sum())
                dist=100*(weights@num)/(weights@den)
                values=None
            else:
                values=np.array([o[metric]*(100 if metric=='cap_hit' else 1) for o in observations])
                estimate,dist=float(values.mean()),weights@values
            vectors[cell,method,phase,metric]=(estimate,dist,values)

summary=[]
for (cell,method,phase,metric),(estimate,dist,_) in vectors.items():
    lo,hi=np.quantile(dist,[.025,.975])
    summary.append(dict(ratio=cell[0],cap=cell[1],method=method,phase=phase,metric=metric,
                        estimate=estimate,ci95_low=lo,ci95_high=hi,n_scenarios=32,
                        fixed_checkpoints=3 if method=='neural' else 0))
# Match original means exactly. Only interval resampling seed/count changes.
old_metrics={'service_rate':'served','passenger_service':'passenger','cargo_service':'cargo','dispatches':'dispatches','cap_hit':'cap_hit'}
with (SOURCE/'analysis/summary.csv').open() as handle:
    archived=list(csv.DictReader(handle))
for result in summary:
    old=[r for r in archived if int(r['ratio'])==result['ratio'] and int(r['cap'])==result['cap'] and r['method']==result['method'] and r['phase']==result['phase'] and r['metric']==old_metrics[result['metric']] and r['seed']=='pooled_checkpoints']
    assert len(old)==1
    assert abs(float(old[0]['mean'])-result['estimate'])<1e-9

contrasts=[]
paired_data=[]
for contrast,base,target,label in CONTRASTS:
    for method,phase in PIPELINES:
        for metric in METRICS:
            before,before_dist,before_values=vectors[base,method,phase,metric]
            after,after_dist,after_values=vectors[target,method,phase,metric]
            diff=after_dist-before_dist
            primary=(method,phase,metric)==('neural','hybrid','service_rate')
            lo,hi=np.quantile(diff,[.025,.975])
            if primary:
                # Three explicitly designated total-service contrasts in this follow-up.
                adj_lo,adj_hi=np.quantile(diff,[.05/(2*3),1-.05/(2*3)])
            else:
                adj_lo=adj_hi=''
            if before_values is not None:
                individual=after_values-before_values
                wins=int(np.count_nonzero(individual>1e-10));ties=int(np.count_nonzero(abs(individual)<=1e-10));losses=int(np.count_nonzero(individual< -1e-10))
                for seed,value in zip(seeds,individual,strict=True):
                    paired_data.append(dict(contrast=contrast,method=method,phase=phase,metric=metric,instance_seed=seed,difference=value))
            else:
                wins=ties=losses=''
            contrasts.append(dict(contrast=contrast,label=label,method=method,phase=phase,metric=metric,
                                  before=before,after=after,difference=after-before,ci95_low=lo,ci95_high=hi,
                                  primary_family=primary,bonferroni_ci_level=98.3333333333 if primary else '',
                                  bonferroni_low=adj_lo,bonferroni_high=adj_hi,positive_scenarios=wins,zero_scenarios=ties,negative_scenarios=losses,n_scenarios=32))
# Within-start improvements and whether improvement differs by endpoint.
gains=[]
for method in ['neural','insertion']:
    for ratio,cap in cells:
        raw,rd,_=vectors[(ratio,cap),method,'raw','service_rate']
        hybrid,hd,_=vectors[(ratio,cap),method,'hybrid','service_rate']
        lo,hi=np.quantile(hd-rd,[.025,.975])
        gains.append(dict(ratio=ratio,cap=cap,method=method,gain_pp=hybrid-raw,ci95_low=lo,ci95_high=hi))
interaction=[]
for contrast,base,target,label in CONTRASTS:
    br,brd,_=vectors[base,'neural','raw','service_rate'];bh,bhd,_=vectors[base,'neural','hybrid','service_rate']
    tr,trd,_=vectors[target,'neural','raw','service_rate'];th,thd,_=vectors[target,'neural','hybrid','service_rate']
    distribution=(thd-trd)-(bhd-brd)
    lo,hi=np.quantile(distribution,[.025,.975])
    interaction.append(dict(contrast=contrast,label=label,lns_gain_difference_pp=(th-tr)-(bh-br),ci95_low=lo,ci95_high=hi,scope='exploratory pointwise contrast'))
write_csv('cell_summary.csv',summary)
write_csv('scenario_aggregates.csv',instance_table)
write_csv('paired_contrasts.csv',contrasts)
write_csv('scenario_paired_differences.csv',paired_data)
write_csv('lns_improvements.csv',gains)
write_csv('lns_gain_contrasts.csv',interaction)
manifest=dict(analysis_type='follow-up reanalysis of archived outcomes',orders=50,n_scenarios=32,
              cells=len(cells),archived_plans=len(rows),bootstrap_draws=BOOTSTRAPS,bootstrap_seed=BOOTSTRAP_SEED,
              resampling='32 paired scenarios, fixed checkpoints averaged within scenario',
              primary_family='neural + 0.5s LNS total-service change: cap6->9, cap9->12, ratio30->90',
              multiplicity='95% pointwise percentile intervals; additional 98.333% Bonferroni marginal percentile intervals for 3 designated follow-up primary contrasts; bootstrap coverage is approximate',
              pairing='cap slice has identical input files; ratio slice shares seeds but type-dependent demand fields change',
              source_files={str(raw_path.relative_to(HERE.parents[2])):sha(raw_path),str((SOURCE/'protocol.json').relative_to(HERE.parents[2])):sha(SOURCE/'protocol.json')},
              software=dict(python=platform.python_version(),numpy=np.__version__),
              source_integrity='archived input hashes and summary means verified; 3328 plan records checked for internal count/dispatch consistency',
              inferential_scope='conditional on frozen checkpoints and single archived LNS run per start')
(HERE/'analysis_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
for result in contrasts:
    if result['primary_family']:print(result)
print('LNS gain contrasts',interaction)
