"""One isolated single-threaded search, with all candidate audits retained."""
import argparse,hashlib,json,math,signal,time
from pathlib import Path
import torch
from cpu_search_pilot import PilotSA,PilotGA,P,SNAP,Config,source,STATS

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--output',required=True);parser.add_argument('--instance',type=int,required=True)
 parser.add_argument('--seed',type=int,required=True);parser.add_argument('--method',choices=['sa_fixed_objective','ga_objective'],required=True)
 args=parser.parse_args();out=Path(args.output);out.mkdir(exist_ok=False)
 task=dict(instance=args.instance,search_seed=args.seed,method=args.method,status='running',evaluations=0,maximum_evaluations=1000,timeout_seconds=600,threads=1,cost_version=4,guard_version=1)
 def save():(out/'result.json').write_text(json.dumps(task,indent=2))
 started=time.monotonic();save()
 def timeout(signum,frame):raise TimeoutError('Per-search 600 second limit')
 signal.signal(signal.SIGALRM,timeout);signal.alarm(600)
 try:
  scenario=P/'scenarios/preflight_n50_seed617503.pt'
  bundle=torch.load(scenario,map_location='cpu',weights_only=False);sample=bundle['data'][args.instance]
  task['scenario_sha256']=hashlib.sha256(scenario.read_bytes()).hexdigest()
  profile=json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text())
  Config.set_normalization_profile(50,profile);task['effective_normalization']=Config.get_normalization_profile(50)
  Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
  assert Config.PASSENGER_MAX_RIDE_TIME_MINUTES==bundle['meta']['total_ride_minutes']
  common=dict(num_vehicles=9,eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),allow_reject=True,fill_missing_orders=False,seed=args.seed)
  if args.method=='sa_fixed_objective':
   params=dict(iterations=999,initial_temperature=50,cooling_rate=.995,scoring_mode='objective')
   solver=PilotSA(**params,**common)
  else:
   params=dict(population_size=10,generations=100,mutation_rate=.2,elite_size=2)
   solver=PilotGA(**params,**common)
  task['solver_parameters']=params;task['common_parameters']=common;records=[];best=None
  oldfile=P/'cpu_search_pilot_results_v3'/f'{args.instance}_{args.seed}_{args.method}.jsonl'
  original=[json.loads(line) for line in oldfile.read_text().splitlines()]
  assert len(original)==100
  def record(score,info,proposal):
   nonlocal best
   a=info['independent_audit'];index=len(records)+1
   row=dict(evaluation=index,seconds=time.monotonic()-started,objective=info['objective_cost'],raw_cost=info['raw_total_cost'],search_score=score,completed=a['completed'],audit=a,actions=info['action_trace'],proposal=proposal,fallback_count=info.get('mask_replay_fallback_count'))
   with (out/'candidates.jsonl').open('a') as stream:stream.write(json.dumps(row)+'\n')
   records.append(row);task['evaluations']=index
   assert a['hard_valid'] and a['unfulfilled']==0 and math.isfinite(score) and math.isfinite(row['objective']),row
   if index<=100:
    previous=original[index-1]
    assert row['actions']==previous['actions'] and row['proposal']==previous['proposal'] and abs(row['objective']-previous['objective'])<.02,('prefix_not_reproducible',index)
   if best is None or score<best['search_score']:best=row
   if index in (100,300,1000):
    task.setdefault('budget_points',[]).append(dict(evaluations=index,seconds=row['seconds'],best_objective=best['objective'],best_raw_cost=best['raw_cost'],completed=best['completed'],best_evaluation=best['evaluation'],audit=best['audit']))
    save()
   if index%100==0:
    print(f"PROGRESS {args.instance}/{args.seed}/{args.method} {index}/1000 best={best['objective']:.4f} completed={best['completed']} elapsed={row['seconds']:.1f}s",flush=True)
  solver.recorder=record;save();info=solver.solve(sample)
  assert len(records)==1000 and len(task['budget_points'])==3
  assert abs(info['objective_cost']-best['objective'])<.02 and info['action_trace']==best['actions']
  assert STATS['failed_recoveries']==0
  task.update(status='completed',prefix_100_reproduced=True,final_audit=info['independent_audit'],guard_stats=dict(STATS),unique_proposals=len({json.dumps(x['proposal']) for x in records}),unique_actions=len({tuple(x['actions']) for x in records}))
 except BaseException as exc:task.update(status='failed',error=repr(exc));raise
 finally:signal.alarm(0);task['elapsed_seconds']=time.monotonic()-started;save()

if __name__=='__main__':main()
