"""Frozen, previously unused N50 confirmation set. Launch only after development."""
import argparse,concurrent.futures,hashlib,json,math,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];P=Path(__file__).resolve().parent;A=ROOT/'experiments/evaluation_alignment_20261103'

def worker(args):
 import signal
 sys.path.insert(0,str(A))
 from cached_search import CachedSA,CachedGA
 from cpu_search_pilot import Config,SNAP,source,STATS
 import torch
 out=Path(args.output);out.mkdir(parents=True,exist_ok=False);task=json.loads(args.task);plan=json.loads((P/'confirmation_v1/plan.json').read_text());started=time.monotonic()
 result=dict(status='running',task=task,evaluations=0)
 def save():(out/'result.json').write_text(json.dumps(result,indent=2))
 def timeout(*_):raise TimeoutError('Confirmation worker 900s limit')
 signal.signal(signal.SIGALRM,timeout);signal.alarm(900);save()
 try:
  scenario=P/'confirmation_n50_seed803219.pt';assert hashlib.sha256(scenario.read_bytes()).hexdigest()==plan['scenario_sha256']
  bundle=torch.load(scenario,map_location='cpu',weights_only=False);sample=bundle['data'][task['instance']]
  Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
  Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
  assert Config.PASSENGER_MAX_RIDE_TIME_MINUTES==bundle['meta']['total_ride_minutes']
  config=plan['selected'][task['method']]
  common=dict(num_vehicles=9,seed=task['seed'],eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),allow_reject=True,fill_missing_orders=False)
  if task['method']=='SA':solver=CachedSA(**common,iterations=959,initial_temperature=config['temperature'],cooling_rate=.995,scoring_mode='objective')
  else:solver=CachedGA(**common,population_size=config['population'],generations=960//config['population'],elite_size=config['elite'],mutation_rate=.2)
  def record(score,info,proposal):
   result['evaluations']+=1;a=info['independent_audit'];i=result['evaluations']
   row=dict(evaluation=i,objective=info['objective_cost'],audit=a,actions=info['action_trace'])
   with (out/'candidates.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
   assert a['hard_valid'] and a['unfulfilled']==0 and math.isfinite(score)
   if i%96==0:save();print(task,i,'/960',flush=True)
  solver.recorder=record;info=solver.solve(sample)
  assert result['evaluations']==960 and STATS['failed_recoveries']==0
  result.update(status='completed',solution=info,cache_hits=solver.cache_hits,cache_misses=solver.cache_misses,guard_stats=dict(STATS))
 except BaseException as exc:result.update(status='failed',error=repr(exc));raise
 finally:signal.alarm(0);result['seconds']=time.monotonic()-started;save()

def launch():
 dev=json.loads((P/'development_v1/status.json').read_text());assert dev['status']=='completed' and len(dev['rows'])==32
 rows=dev['rows'];scores={c:sum(r['objective'] for r in rows if r['task']['config']==c)/8 for c in ['sa_t50','sa_t575','ga_p10','ga_p48']}
 sa='sa_t575' if scores['sa_t575']<scores['sa_t50']-.02 else 'sa_t50'
 ga='ga_p10' if scores['ga_p10']<scores['ga_p48']-.02 else 'ga_p48'
 selected={'SA':next(r['task'] for r in rows if r['task']['config']==sa),'GA':next(r['task'] for r in rows if r['task']['config']==ga)}
 selected={k:{key:value for key,value in v.items() if key not in ('instance','seed','label')} for k,v in selected.items()}
 out=P/'confirmation_v1';out.mkdir(exist_ok=False);scenario=P/'confirmation_n50_seed803219.pt'
 # Selection frozen before generating or observing confirmation instances.
 selection=dict(selected=selected,development_scores=scores,rule='development plan only; no confirmation data inspected')
 (out/'selection.json').write_text(json.dumps(selection,indent=2))
 subprocess.run([sys.executable,str(A/'snapshot/experiments/sensitivity_20261030/scenarios.py'),'--output',str(scenario),'--samples','32','--seed','803219','--graph-size','50','--ratio','.6'],check=True,timeout=120)
 tasks=[dict(instance=i,seed=s,method=m) for i in range(32) for s in (1234,4321,8765) for m in ('SA','GA')]
 models=json.loads((A/'MODEL_MANIFEST.json').read_text())
 plan=dict(scope='previously unused confirmation set; configs and models frozen before generation; no tuning on this set',samples=32,seed=803219,selected=selected,scenario_sha256=hashlib.sha256(scenario.read_bytes()).hexdigest(),models=models,search_seeds=[1234,4321,8765],evaluations_per_search=960,max_workers=4,total_timeout_seconds=10800,worker_timeout_seconds=900,tasks=tasks,selection_sha256=hashlib.sha256((out/'selection.json').read_bytes()).hexdigest(),source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),A/'cached_search.py',A/'sa_isolated.py',A/'evaluate_normalized.py']})
 (out/'plan.json').write_text(json.dumps(plan,indent=2));status=dict(status='running',completed=[],model_rows=[]);started=time.monotonic()
 def save():(out/'status.json').write_text(json.dumps(status,indent=2))
 save()
 try:
  # Sequential neural inference first, sharing the exact frozen scenario file.
  for model in models:
   label=f"{model['policy']}_{model['seed']}";dest=out/'models'/label;dest.parent.mkdir(exist_ok=True)
   assert hashlib.sha256(Path(model['checkpoint']).read_bytes()).hexdigest()==model['sha256']
   cmd=[sys.executable,str(A/'cpu_entry.py'),str(A/'evaluate_normalized.py'),'--scenario',str(scenario),'--output-dir',str(dest),'--checkpoint',model['checkpoint'],'--batch-size','16','--max-concurrent-open-orders','6','--enable-delivery-viability','--no-cuda']
   print('MODEL',label,flush=True);t=time.monotonic()
   with (out/(label+'.log')).open('w') as f:subprocess.run(cmd,cwd=A/'snapshot',stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONUNBUFFERED='1'),timeout=300,check=True)
   audit=json.loads((dest/'audit.json').read_text());assert audit['samples']==audit['hard_valid']==32 and audit['unfulfilled_total']==0
   status['model_rows'].append(dict(model=label,seconds=time.monotonic()-t,audit=audit));save()
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for start in range(0,len(tasks),4):
    def run(task):
     label=f"{task['instance']}_{task['seed']}_{task['method']}";remaining=10800-(time.monotonic()-started);assert remaining>0
     print('RUN',label,flush=True)
     with (out/(label+'.log')).open('w') as f:subprocess.run([sys.executable,str(Path(__file__).resolve()),'--task',json.dumps(task),'--output',str(out/'baselines'/label)],stdout=f,stderr=subprocess.STDOUT,timeout=min(930,remaining),check=True)
     r=json.loads((out/'baselines'/label/'result.json').read_text());assert r['status']=='completed';print('DONE',label,round(r['seconds'],1),'s',flush=True);return label
    completed=list(pool.map(run,tasks[start:start+4]));status['completed'].extend(completed);save();print('TOTAL',len(status['completed']),'/192 baseline searches',flush=True)
  status['status']='completed'
 except BaseException as exc:status.update(status='failed',error=repr(exc));raise
 finally:status['seconds']=time.monotonic()-started;save()

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--task');parser.add_argument('--output');args=parser.parse_args()
 worker(args) if args.task else launch()
