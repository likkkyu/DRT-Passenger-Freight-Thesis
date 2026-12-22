"""Bounded local CPU development diagnosis. No torch import in supervisor."""
import concurrent.futures,hashlib,json,os,platform,subprocess,sys,threading,time
from pathlib import Path
P=Path(__file__).resolve().parent;OUT=P/'budget_curve_v1'

def main():
 OUT.mkdir(exist_ok=False)
 tasks=[dict(instance=i,seed=s,method=m) for i in range(2) for s in (1234,4321) for m in ('sa_fixed_objective','ga_objective')]
 plan=dict(scope='development budget diagnosis only; same two previously inspected instances; not final paper benchmark',tasks=tasks,search_evaluations=1000,prefix_budgets=[100,300,1000],max_workers=min(4,os.cpu_count() or 1),worker_threads=1,per_run_timeout_seconds=600,total_timeout_seconds=1500,no_parameter_tuning=True,scope_excludes=['GPU','training','final holdout','pax_lex expansion'],platform=platform.platform(),python=sys.executable,code_sha256={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [P/'budget_curve_worker.py',P/'cpu_search_pilot.py',P/'sa_isolated.py']},scenario_sha256=hashlib.sha256((P/'scenarios/preflight_n50_seed617503.pt').read_bytes()).hexdigest())
 (OUT/'plan.json').write_text(json.dumps(plan,indent=2))
 source=json.loads((P/'SOURCE_MANIFEST.json').read_text())
 assert all(hashlib.sha256((P/'snapshot'/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in source)
 report=dict(status='running',completed=[],failed=[]);lock=threading.Lock();stop=threading.Event();started=time.monotonic()
 def save():(OUT/'status.json').write_text(json.dumps(report,indent=2))
 save()
 def run(t):
  if stop.is_set():return dict(task=t,status='not_started_after_failure')
  label=f"{t['instance']}_{t['seed']}_{t['method']}";remaining=1500-(time.monotonic()-started)
  if remaining<=0:raise TimeoutError('Supervisor total time budget')
  cmd=[sys.executable,str(P/'budget_curve_worker.py'),'--output',str(OUT/label),'--instance',str(t['instance']),'--seed',str(t['seed']),'--method',t['method']]
  print('RUN',label,flush=True)
  try:
   with (OUT/(label+'.log')).open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=min(630,remaining),cwd=P/'snapshot')
   row=json.loads((OUT/label/'result.json').read_text());assert row['status']=='completed'
   with lock:report['completed'].append(label);save()
   print('DONE',label,round(row['elapsed_seconds'],1),'s',flush=True)
   return row
  except BaseException as exc:
   stop.set()
   with lock:report['failed'].append(dict(task=t,error=repr(exc)));save()
   print('FAILED',label,repr(exc),flush=True)
   return dict(task=t,status='failed',error=repr(exc))
 try:
  with concurrent.futures.ThreadPoolExecutor(max_workers=plan['max_workers']) as pool:results=list(pool.map(run,tasks))
  report['status']='completed' if all(x['status']=='completed' for x in results) else 'failed'
 finally:report['elapsed_seconds']=time.monotonic()-started;save()
 if report['status']!='completed':raise RuntimeError('Budget diagnosis did not fully complete; preserve partial evidence')

if __name__=='__main__':main()
