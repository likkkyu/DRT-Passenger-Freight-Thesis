"""Complete paired window analysis, conditional on fixed trained policies.

Read every endpoint and every seed; no selection on response direction. Baseline
1.0 results are reused, with independent instance IDs preserved throughout.
"""
from pathlib import Path
import json,csv,hashlib,statistics
import numpy as np
P=Path(__file__).resolve().parent;ROOT=P.parents[1]


def main():
 out=P/'window_v1';protocol=json.loads((out/'protocol.json').read_text());n=protocol['samples'];assert n==32
 for name,digest in protocol['source_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
 for endpoint in protocol['endpoints']:assert hashlib.sha256(Path(endpoint['scenario']).read_bytes()).hexdigest()==endpoint['scenario_sha256']
 mainparent=Path(protocol['base_outputs_reused']['neural']).parent
 assert json.loads((mainparent/'analysis.json').read_text())['status']=='passed'
 scenarios={.5:out/'tw05_neural',1.:Path(protocol['base_outputs_reused']['neural']),1.5:out/'tw15_neural'}
 results={};raw=[]
 def extract(method,seed,factor,row):
  a=row['audit'];assert not a['violations'] and not a['unfulfilled'] and all(k>=4 for k in row['completed_per_trip'])
  c=row.get('independent_cost',row.get('cost'));assert c is not None
  return dict(method=method,repeat_seed=seed,window_multiplier=factor,instance=row['instance'],completed=a['completed'],service_pct=a['completed']*2.,objective=c['objective'],raw_cost=c['raw_cost'],energy_fee=c['energy'],passenger_delay_fee=c['passenger_delay_cost'],cargo_delay_fee=c['cargo_delay_cost'],rejection_penalty=c['reject_penalty'],vehicles=a['vehicles'],passenger_completed=row['passenger_completed'],passenger_total=row['passenger_total'],cargo_completed=row['cargo_completed'],cargo_total=row['cargo_total'])
 for factor,directory in scenarios.items():
  status=json.loads((directory/'report.json').read_text());assert status['status']=='completed'
  results[factor]={}
  for spec in protocol['models']:
   label=f"{spec['policy']}_{spec['seed']}";d=json.loads((directory/f'{label}.json').read_text());assert d['model']==spec and len(d['rows'])==n
   records=[]
   for i,row in enumerate(d['rows']):
    assert row['instance']==i;record=extract('learned',spec['seed'],factor,row);raw.append(record);records.append(record)
   results[factor][spec['seed']]=records
 lns={}
 parent=Path(protocol['base_outputs_reused']['LNS']);assert json.loads((parent/'report.json').read_text())['status']=='completed'
 records=[]
 for i in range(n):
  d=json.loads((parent/f'instance_{i}.json').read_text());selected=[r for r in d['LNS'] if r['seed']==1234];assert len(selected)==1
  records.append(extract('LNS',1234,1.,dict(selected[0],instance=i)))
 lns[1.]=records;raw.extend(records)
 for factor,label in [(.5,'tw05'),(1.5,'tw15')]:
  d=json.loads((out/f'{label}_lns/report.json').read_text());assert d['status']=='completed' and d['factor']==factor and d['search_seed']==1234 and len(d['rows'])==n
  records=[]
  for i,row in enumerate(d['rows']):assert row['instance']==i;records.append(extract('LNS',1234,factor,row))
  lns[factor]=records;raw.extend(records)
 assert len(raw)==384
 # Identity and class denominators must agree across every paired condition.
 for i in range(n):
  denominators={(r['passenger_total'],r['cargo_total']) for r in raw if r['instance']==i};assert len(denominators)==1
 keys=['service_pct','objective','raw_cost','energy_fee','passenger_delay_fee','cargo_delay_fee','rejection_penalty','vehicles']
 matrix={factor:{key:np.mean([[results[factor][seed][i][key] for i in range(n)] for seed in [1234,4321,8765]],axis=0) for key in keys} for factor in scenarios}
 lm={factor:{key:np.array([r[key] for r in lns[factor]]) for key in keys} for factor in scenarios}
 rng=np.random.default_rng(8162049);ids=rng.integers(0,n,size=(10000,n))
 def describe(x):
  lo,hi=np.percentile(x[ids].mean(axis=1),[2.5,97.5]);return dict(mean=float(x.mean()),conditional_instance_percentile_CI95=[float(lo),float(hi)])
 summary={str(factor):{key:describe(x) for key,x in matrix[factor].items()} for factor in scenarios}
 lsummary={str(factor):{key:describe(x) for key,x in lm[factor].items()} for factor in scenarios}
 effects={key:describe(matrix[1.5][key]-matrix[.5][key]) for key in keys}
 leffects={key:describe(lm[1.5][key]-lm[.5][key]) for key in keys}
 seeds=[]
 for seed in [1234,4321,8765]:
  low=results[.5][seed];high=results[1.5][seed]
  seeds.append(dict(training_seed=seed,narrow_service_pct=statistics.mean(r['service_pct'] for r in low),wide_service_pct=statistics.mean(r['service_pct'] for r in high),wide_minus_narrow_pp=statistics.mean(b['service_pct']-a['service_pct'] for a,b in zip(low,high))))
 class_effects={}
 for factor in scenarios:
  items=[r for seed in [1234,4321,8765] for r in results[factor][seed]]
  pt=sum(r['passenger_total'] for r in items);ct=sum(r['cargo_total'] for r in items)
  class_effects[str(factor)]=dict(passenger_service_pct=100*sum(r['passenger_completed'] for r in items)/pt,cargo_service_pct=100*sum(r['cargo_completed'] for r in items)/ct,scope='request-weighted descriptive coverage, not independent-request inference')
 analysis=dict(status='passed',scope=protocol['scope'],independent_paired_instances=32,neural_final_plans=288,LNS_final_plans=96,all_final_plans_hard_valid=True,unfulfilled=0,learned=summary,LNS_fixed_seed= lsummary,learned_wide_minus_narrow=effects,LNS_wide_minus_narrow=leffects,per_training_seed=seeds,training_seed_mean_effect_pp=statistics.mean(r['wide_minus_narrow_pp'] for r in seeds),training_seed_effect_sample_sd_pp=statistics.stdev(r['wide_minus_narrow_pp'] for r in seeds),class_coverage=class_effects,bootstrap=dict(seed=8162049,resamples=10000,unit='same base-instance ID across all conditions and models',intervals='pointwise conditional instance uncertainty; not training-population intervals',hypothesis_tests='none'),interpretation='Only passenger pickup deadlines change. Wider windows preserve every original physical solution at the same C4 cost, but finite greedy or LNS constructions can respond nonmonotonically. Do not interpret a heuristic decline as worsened mathematical optimum or real-world causal effect. LNS one-search-seed response is a reference, not an exact optimum or a training-seed comparison.',analysis_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),software=dict(numpy=np.__version__))
 (out/'analysis.json').write_text(json.dumps(analysis,indent=2))
 with (out/'raw_window_plans.csv').open('w') as f:
  writer=csv.DictWriter(f,fieldnames=list(raw[0]));writer.writeheader();writer.writerows(raw)
 print('PASS full paired hard4-window analysis:',32,'instances,',288,'neural and',96,'LNS plans; mean learned effect pp',analysis['training_seed_mean_effect_pp'])
if __name__=='__main__':main()
