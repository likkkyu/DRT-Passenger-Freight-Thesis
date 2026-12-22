"""Predeclared bounded development selection. No holdout or manuscript claims."""
import argparse,concurrent.futures,hashlib,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];P=Path(__file__).resolve().parent;ALIGN=ROOT/'experiments/evaluation_alignment_20261103'

def worker(args):
 import signal
 sys.path.insert(0,str(ALIGN))
 from cached_search import CachedSA,CachedGA
 from cpu_search_pilot import Config,SNAP,source,STATS
 import torch
 task=json.loads(args.task);out=P/'development_v1'/task['label'];out.mkdir(exist_ok=False)
 result=dict(task=task,status='running',evaluations=0,budget_points=[]);started=time.monotonic()
 def save():(out/'result.json').write_text(json.dumps(result,indent=2))
 def timeout(*_):raise TimeoutError('Development worker 600s limit')
 signal.signal(signal.SIGALRM,timeout);signal.alarm(600);save()
 try:
  bundle=torch.load(P/'development_n50_seed614729.pt',map_location='cpu',weights_only=False);sample=bundle['data'][task['instance']]
  Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
  Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
  assert Config.PASSENGER_MAX_RIDE_TIME_MINUTES==bundle['meta']['total_ride_minutes']
  common=dict(num_vehicles=9,seed=task['seed'],eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),allow_reject=True,fill_missing_orders=False)
  if task['config'].startswith('sa_'):solver=CachedSA(**common,iterations=959,initial_temperature=task['temperature'],cooling_rate=.995,scoring_mode='objective')
  else:solver=CachedGA(**common,population_size=task['population'],generations=960//task['population'],mutation_rate=.2,elite_size=task['elite'])
  best=None
  def record(score,info,proposal):
   nonlocal best
   result['evaluations']+=1;idx=result['evaluations'];a=info['independent_audit']
   row=dict(evaluation=idx,objective=info['objective_cost'],raw_cost=info['raw_total_cost'],actions=info['action_trace'],audit=a,cache_hits=solver.cache_hits,cache_misses=solver.cache_misses,seconds=time.monotonic()-started)
   with (out/'candidates.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
   assert a['hard_valid'] and a['unfulfilled']==0 and __import__('math').isfinite(score)
   if best is None or score<best['objective']:best=row
   if idx in (96,288,960):result['budget_points'].append(dict(budget=idx,objective=best['objective'],raw_cost=best['raw_cost'],completed=best['audit']['completed'],audit=best['audit']))
   if idx%96==0:save();print(task['label'],idx,'/960','best',round(best['objective'],4),'completed',best['audit']['completed'],flush=True)
  solver.recorder=record;info=solver.solve(sample)
  assert result['evaluations']==960 and abs(info['objective_cost']-best['objective'])<.02 and STATS['failed_recoveries']==0
  result.update(status='completed',objective=info['objective_cost'],raw_cost=info['raw_total_cost'],audit=info['independent_audit'],cache_hits=solver.cache_hits,cache_misses=solver.cache_misses,guard_stats=dict(STATS))
 except BaseException as exc:result.update(status='failed',error=repr(exc));raise
 finally:signal.alarm(0);result['seconds']=time.monotonic()-started;save()

def launch():
 assert json.loads((ALIGN/'CACHE_REGRESSION.json').read_text())['status']=='passed'
 sys.path.insert(0,str(ALIGN/'snapshot/experiments/sensitivity_20261030'))
 # Generate in a separate process; supervisor must remain free of torch.
 if not (P/'development_n50_seed614729.pt').exists():
  subprocess.run([sys.executable,str(ALIGN/'snapshot/experiments/sensitivity_20261030/scenarios.py'),'--output',str(P/'development_n50_seed614729.pt'),'--samples','4','--seed','614729','--graph-size','50','--ratio','.6'],check=True,timeout=120)
 out=P/'development_v1';out.mkdir(exist_ok=False)
 configs=[dict(config='sa_t50',temperature=50),dict(config='sa_t575',temperature=575),dict(config='ga_p10',population=10,elite=2),dict(config='ga_p48',population=48,elite=4)]
 tasks=[dict(c,instance=i,seed=s,label=f"{i}_{s}_{c['config']}") for i in range(4) for s in (1234,4321) for c in configs]
 plan=dict(scope='independent development instances; no final test or significance claims',scenario_sha256=hashlib.sha256((P/'development_n50_seed614729.pt').read_bytes()).hexdigest(),tasks=tasks,evaluations_per_run=960,max_workers=4,per_run_limit=600,total_limit=2400,selection_rule='select lowest mean normalized objective separately for SA and GA over all 4 instances and both search seeds; no model/test results used',ties='within 0.02 retain original SA t50 or original GA p48',cache='run-local exact candidate reuse; regression passed against uncached archived trajectories',source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),ALIGN/'cached_search.py',ALIGN/'sa_isolated.py']})
 (out/'plan.json').write_text(json.dumps(plan,indent=2));started=time.monotonic();status=dict(status='running',rows=[])
 def save():(out/'status.json').write_text(json.dumps(status,indent=2))
 save()
 # Fixed batches limit continuation after any scientific/numerical failure.
 try:
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for start in range(0,len(tasks),4):
    batch=tasks[start:start+4]
    def run(t):
     remaining=2400-(time.monotonic()-started);assert remaining>0
     print('RUN',t['label'],flush=True)
     with (out/(t['label']+'.log')).open('w') as log:subprocess.run([sys.executable,str(Path(__file__).resolve()),'--task',json.dumps(t)],stdout=log,stderr=subprocess.STDOUT,timeout=min(630,remaining),check=True)
     r=json.loads((out/t['label']/'result.json').read_text());assert r['status']=='completed';print('DONE',t['label'],round(r['seconds'],1),'s',flush=True);return r
    results=list(pool.map(run,batch));status['rows'].extend(results);save()
  status['status']='completed'
 except BaseException as exc:status.update(status='failed',error=repr(exc));raise
 finally:status['seconds']=time.monotonic()-started;save()

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--task');args=parser.parse_args()
 worker(args) if args.task else launch()
