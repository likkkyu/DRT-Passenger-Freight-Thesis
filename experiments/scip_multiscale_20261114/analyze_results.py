"""Integrity-checked paired descriptive analysis for completed formal outputs."""
import argparse,csv,json,math,random,statistics
from pathlib import Path

def ci(values,seed=20261114,reps=10000):
 if not values:return [None,None]
 rng=random.Random(seed);n=len(values);means=sorted(sum(values[rng.randrange(n)] for _ in range(n))/n for _ in range(reps))
 return [means[int(.025*reps)],means[min(reps-1,int(.975*reps))]]
def mean(x):return statistics.fmean(x) if x else None
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--drl-root',required=True);ap.add_argument('--scip-root',required=True);ap.add_argument('--output',required=True);ap.add_argument('--sizes',type=int,nargs='+');a=ap.parse_args()
 plan=json.loads(Path(a.plan).read_text());out=Path(a.output);out.mkdir(parents=True,exist_ok=False);rows=[];summary=[]
 for nstr,sc in sorted(plan['scenarios'].items(),key=lambda x:int(x[0])):
  n=int(nstr);droot=Path(a.drl_root);candidates=([droot/'report.json'] if (droot/'report.json').exists() else list(droot.glob('**/report.json')))
  if a.sizes and n not in a.sizes:continue
  dpaths=[]
  for path in candidates:
   candidate=json.loads(path.read_text())
   if candidate.get('method')=='frozen_historical_DRL_greedy' and candidate.get('graph_size')==n:dpaths.append(path)
  if not dpaths:raise RuntimeError(f'N{n}: no DRL reports found')
  dmap={}
  for path in dpaths:
   dr=json.loads(path.read_text())
   if dr['status']!='completed':raise RuntimeError(f'Incomplete DRL shard {path}')
   for x in dr['rows']:
    if x['instance'] in dmap:raise RuntimeError(f'Duplicate DRL N{n} instance {x["instance"]}')
    dmap[x['instance']]=x
  if set(dmap)!=set(range(sc['samples'])):raise RuntimeError(f'N{n}: missing DRL instances {sorted(set(range(sc["samples"]))-set(dmap))}')
  smap={}
  sroot=Path(a.scip_root);spaths=([sroot/'report.json'] if (sroot/'report.json').exists() else list(sroot.glob('**/report.json')))
  for path in spaths:
   r=json.loads(path.read_text())
   if r.get('method')!='strict_insertion_plus_SCIP' or r.get('graph_size')!=n:continue
   if r['status']!='completed':raise RuntimeError(f'Incomplete SCIP shard {path}')
   for x in r['rows']:
    if x['instance'] in smap:raise RuntimeError(f'Duplicate N{n} instance {x["instance"]}')
    smap[x['instance']]=x
  if set(smap)!=set(range(sc['samples'])):raise RuntimeError(f'N{n}: missing SCIP instances {sorted(set(range(sc["samples"]))-set(smap))}')
  for i in range(sc['samples']):
   d=dmap[i];s=smap[i]
   if d['audit']['violations'] or d['audit']['unfulfilled'] or s['final']['audit']['violations'] or s['final']['audit']['unfulfilled']:raise RuntimeError(f'Hard-invalid N{n} instance {i}')
   dc=d['cost'];ic=s['initial']['cost'];fc=s['final']['cost']
   row=dict(graph_size=n,instance=i,drl_completed=d['audit']['completed'],insertion_completed=s['initial']['audit']['completed'],scip_completed=s['final']['audit']['completed'],drl_objective=dc['objective'],insertion_objective=ic['objective'],scip_objective=fc['objective'],drl_raw_cost=dc['raw_cost'],insertion_raw_cost=ic['raw_cost'],scip_raw_cost=fc['raw_cost'],drl_energy=dc['energy'],insertion_energy=ic['energy'],scip_energy=fc['energy'],drl_passenger_delay_cost=dc['passenger_delay_cost'],insertion_passenger_delay_cost=ic['passenger_delay_cost'],scip_passenger_delay_cost=fc['passenger_delay_cost'],drl_cargo_delay_cost=dc['cargo_delay_cost'],insertion_cargo_delay_cost=ic['cargo_delay_cost'],scip_cargo_delay_cost=fc['cargo_delay_cost'],drl_vehicle_cost=dc['vehicle_cost'],insertion_vehicle_cost=ic['vehicle_cost'],scip_vehicle_cost=fc['vehicle_cost'],drl_reject_penalty=dc['reject_penalty'],insertion_reject_penalty=ic['reject_penalty'],scip_reject_penalty=fc['reject_penalty'],drl_inference_seconds=d['inference_seconds'],insertion_seconds=s['insertion_seconds'],scip_build_seconds=s['result']['build_seconds'],scip_solve_seconds=s['result']['solve_seconds'],scip_external_seconds=s['solver_external_seconds'],scip_pipeline_seconds=s['insertion_seconds']+s['solver_external_seconds'],scip_status=s['result']['status'],scip_nodes=s['result']['nodes'],scip_dual_bound=s['result']['dual_bound'],scip_gap=s['result']['gap'])
   rows.append(row)
  z=[x for x in rows if x['graph_size']==n];objdiff=[x['drl_objective']-x['scip_objective'] for x in z];servdiff=[x['drl_completed']/n-x['scip_completed']/n for x in z]
  drlt=mean([x['drl_inference_seconds'] for x in z]);inst=mean([x['insertion_seconds'] for x in z]);pipe=mean([x['scip_pipeline_seconds'] for x in z]);gaps=[x['scip_gap'] for x in z]
  components={f'{m}_{k}':mean([x[f'{m}_{k}'] for x in z]) for m in ('drl','insertion','scip') for k in ('raw_cost','energy','passenger_delay_cost','cargo_delay_cost','vehicle_cost','reject_penalty')}
  summary.append(dict(graph_size=n,samples=len(z),drl_service_rate=mean([x['drl_completed']/n for x in z]),insertion_service_rate=mean([x['insertion_completed']/n for x in z]),scip_service_rate=mean([x['scip_completed']/n for x in z]),drl_objective=mean([x['drl_objective'] for x in z]),insertion_objective=mean([x['insertion_objective'] for x in z]),scip_objective=mean([x['scip_objective'] for x in z]),paired_drl_minus_scip_objective=mean(objdiff),paired_objective_95ci=ci(objdiff,20261114+n),paired_drl_minus_scip_service=mean(servdiff),paired_service_95ci=ci(servdiff,20262114+n),drl_better_objective=sum(v<0 for v in objdiff),ties_objective=sum(abs(v)<1e-9 for v in objdiff),scip_better_objective=sum(v>0 for v in objdiff),drl_inference_seconds=drlt,insertion_seconds=inst,scip_build_seconds=mean([x['scip_build_seconds'] for x in z]),scip_solve_seconds=mean([x['scip_solve_seconds'] for x in z]),scip_pipeline_seconds=pipe,insertion_over_drl_time_ratio=inst/drlt,scip_pipeline_over_drl_time_ratio=pipe/drlt,scip_improved_warm_start=sum(x['scip_objective']<x['insertion_objective']-1e-9 for x in z),scip_optimal=sum(x['scip_status']=='optimal' for x in z),scip_finite_gap=sum(math.isfinite(x['scip_gap']) and x['scip_gap']<1e19 for x in z),scip_gap_median=statistics.median(gaps),scip_gap_min=min(gaps),scip_gap_max=max(gaps),scip_nodes_median=statistics.median([x['scip_nodes'] for x in z]),scip_nodes_max=max(x['scip_nodes'] for x in z),**components))
 with (out/'paired_instances.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 (out/'analysis.json').write_text(json.dumps(dict(status='completed',scope='paired descriptive analysis conditional on frozen checkpoints; evaluation instances are units, not training replicates',bootstrap_repetitions=10000,summary=summary),indent=2))
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
