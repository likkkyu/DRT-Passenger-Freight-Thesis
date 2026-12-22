"""Planned complete-case common-instance analysis. Refuse partial runs.

Instance bootstrap is conditional on the six fixed checkpoints. Search seeds,
training seeds, routes and requests are never pooled as independent instances.
"""
from pathlib import Path
import json,hashlib,csv,statistics
import numpy as np
P=Path(__file__).resolve().parent;ROOT=P.parents[1]


def main():
 out=P/'confirmation_v1';plan=json.loads((out/'plan.json').read_text());n=plan['samples'];assert n==32
 assert hashlib.sha256(Path(plan['scenario']).read_bytes()).hexdigest()==plan['scenario_sha256']
 for path,digest in plan['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
 neural=json.loads((out/'neural/report.json').read_text());base=json.loads((out/'baselines/report.json').read_text());assert neural['status']=='completed' and len(neural['models'])==6 and base['status']=='completed' and len(base['rows'])==n
 groups={k:[[] for _ in range(n)] for k in ['learned','service_first','insertion','LNS','SCIP']};raw=[];trained={};scip=[];anytime={str(t):[] for t in [1.,3.,10.]}
 def add(method,instance,seed,row,seconds,load_seconds=None):
  a=row['audit'];assert not a['violations'] and a['unfulfilled']==0
  c=row.get('independent_cost',row.get('cost'));assert c is not None
  record=dict(method=method,instance=instance,repeat_seed=seed,completed=a['completed'],service_pct=a['completed']*2.,objective=c['objective'],raw_cost=c['raw_cost'],energy_fee=c['energy'],distance_km=c['distance'],passenger_delay_fee=c['passenger_delay_cost'],cargo_delay_fee=c['cargo_delay_cost'],vehicle_fee=c['vehicle_cost'],rejection_penalty=c['reject_penalty'],vehicles=a['vehicles'],algorithm_seconds=seconds,model_load_seconds=load_seconds,passenger_completed=row['passenger_completed'],passenger_total=row['passenger_total'],cargo_completed=row['cargo_completed'],cargo_total=row['cargo_total'],min_completed_per_trip=min(row['completed_per_trip'],default=0),hard_invalid=0,unfulfilled=0)
  groups[method][instance].append(record);raw.append(record)
 for spec in plan['models']:
  label=f"{spec['policy']}_{spec['seed']}";d=json.loads((out/'neural'/f'{label}.json').read_text());assert len(d['rows'])==n
  trained[label]=d['rows']
  for i,row in enumerate(d['rows']):
   assert row['instance']==i;add(spec['policy'],i,spec['seed'],row,row['inference_seconds'],d['load_seconds'])
 for i in range(n):
  d=json.loads((out/'baselines'/f'instance_{i}.json').read_text());assert d['instance']==i
  add('insertion',i,None,d['initial'],d['initialization_seconds'])
  assert len(d['LNS'])==3
  for seed,row in zip(plan['search_seeds'],d['LNS']):
   assert row['seed']==seed;add('LNS',i,seed,row,row['total_algorithm_seconds'])
   for key in anytime:anytime[key].append(row['end_to_end_deadline_checkpoints'][key])
  add('SCIP',i,plan['scip_seed'],d['SCIP'],d['SCIP']['total_algorithm_seconds']);scip.append(d['SCIP']['result'])
 assert len(raw)==352
 measures=['service_pct','objective','raw_cost','energy_fee','distance_km','passenger_delay_fee','cargo_delay_fee','vehicle_fee','rejection_penalty','vehicles','algorithm_seconds']
 matrix={method:{key:np.array([statistics.mean(r[key] for r in repeats) for repeats in cases]) for key in measures} for method,cases in groups.items()}
 assert all(len(r)==(3 if k in ['learned','service_first','LNS'] else 1) for k,v in groups.items() for r in v)
 rng=np.random.default_rng(8162037);ids=rng.integers(0,n,size=(10000,n))
 def describe(values):
  lo,hi=np.percentile(values[ids].mean(axis=1),[2.5,97.5]);return dict(mean=float(values.mean()),conditional_instance_percentile_CI95=[float(lo),float(hi)])
 aggregates={method:{key:describe(values) for key,values in fields.items()} for method,fields in matrix.items()}
 for method,cases in groups.items():
  # Each instance has identical class totals across repetitions. Pool requests
  # for class coverage description, but never call their count an inference n.
  pc=sum(statistics.mean(r['passenger_completed'] for r in rs) for rs in cases);pt=sum(rs[0]['passenger_total'] for rs in cases)
  cc=sum(statistics.mean(r['cargo_completed'] for r in rs) for rs in cases);ct=sum(rs[0]['cargo_total'] for rs in cases)
  aggregates[method]['passenger_service_pct']=100*pc/pt if pt else None;aggregates[method]['cargo_service_pct']=100*cc/ct if ct else None
 contrasts={other:{key:describe(matrix['learned'][key]-matrix[other][key]) for key in ['service_pct','objective','algorithm_seconds']} for other in ['service_first','insertion','LNS','SCIP']}
 seed_effects=[]
 for seed in [1234,4321,8765]:
  a=trained[f'learned_{seed}'];b=trained[f'service_first_{seed}'];diff=statistics.mean((x['audit']['completed']-y['audit']['completed'])*2 for x,y in zip(a,b))
  seed_effects.append(dict(training_seed=seed,learned_service_pct=statistics.mean(x['audit']['completed']*2 for x in a),rule_service_pct=statistics.mean(x['audit']['completed']*2 for x in b),paired_service_difference_pp=diff))
 anytime_summary={key:dict(available_runs=sum(r is not None for r in rows),total_runs=len(rows),mean_service_pct_among_available=statistics.mean(r['completed']*2 for r in rows if r is not None) if any(r is not None for r in rows) else None,warning='Unavailable early solutions are not backfilled from future results. Conditional available-case mean is not whole-benchmark quality.') for key,rows in anytime.items()}
 analysis=dict(status='passed',scope=plan['scope'],independent_common_instances=n,observed_final_plans=len(raw),all_final_plans_hard_valid=True,unfulfilled=0,bootstrap=dict(seed=8162037,resamples=10000,unit='common instance ID',method='paired percentile bootstrap, averaging repeated algorithms within instance first',interval_scope='conditional on fixed models/search seeds; pointwise, not simultaneous or training-population intervals',hypothesis_tests='none; report all predeclared contrasts without significance labels'),aggregates=aggregates,learned_minus_control=contrasts,three_training_seed_effects=seed_effects,training_seed_mean_difference_pp=statistics.mean(r['paired_service_difference_pp'] for r in seed_effects),training_seed_difference_sample_sd_pp=statistics.stdev(r['paired_service_difference_pp'] for r in seed_effects),LNS_anytime=anytime_summary,SCIP=dict(status_counts={s:sum(r['status']==s for r in scip) for s in sorted({r['status'] for r in scip})},proven_optimal_instances=sum(r['status']=='optimal' for r in scip),native_gap_values=[r['gap'] for r in scip],relative_gap_to_primal=[r['relative_gap_to_primal'] for r in scip],warning='Native SCIP gap uses a different denominator. Huge sentinel values or no useful lower bound do not establish tight optimality gaps; warm-start performance is not attributed to optimization.'),timing='Algorithm time on same CPU1 thread, sequential methods; neural includes construction, baseline includes initialization. Imports/checkpoint loading and final audits separate. SCIP wrapper includes its own mandatory original-instance audit, plus separately recorded common final audit. No general hardware speedup claim.',selection_warning='Existing weights were trained in the former environment. These results compare deployments in corrected hard4 evaluation, not newly trained pure-component causal ablation.',software=dict(numpy=np.__version__),analysis_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
 (out/'analysis.json').write_text(json.dumps(analysis,indent=2))
 with (out/'raw_final_plans.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(raw[0]));w.writeheader();w.writerows(raw)
 with (out/'method_summary.csv').open('w') as f:
  fields=['method']+measures+['passenger_service_pct','cargo_service_pct'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for method,values in aggregates.items():w.writerow(dict(method=method,**{k:values[k]['mean'] for k in measures},passenger_service_pct=values['passenger_service_pct'],cargo_service_pct=values['cargo_service_pct']))
 print('PASS full confirmation:',n,'common instances,',len(raw),'fully audited final plans')
 for method,values in aggregates.items():print(method,'service',round(values['service_pct']['mean'],4),'J',round(values['objective']['mean'],4),'seconds',round(values['algorithm_seconds']['mean'],3))
if __name__=='__main__':main()
