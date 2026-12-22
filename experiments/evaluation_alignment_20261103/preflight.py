import os,sys,json,subprocess,time,math,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent;snap=p/'snapshot'
sys.path.insert(0,str(snap/'experiments/sensitivity_20261030'));sys.path.insert(0,str(snap))
import torch
torch.set_num_threads(1)
from scenarios import make,save
scenario=p/'scenarios/preflight_n50_seed617503.pt';save(make(samples=2,seed=617503,ratio=.6),scenario)
models=json.loads((p/'MODEL_MANIFEST.json').read_text());rows=[];start=time.time()
env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONUNBUFFERED='1')
report={'scope':'CPU plumbing preflight only; not research performance evidence','status':'running','scenario_sha256':hashlib.sha256(scenario.read_bytes()).hexdigest(),'rows':rows}
def record():(p/'PREFLIGHT_REPORT.json').write_text(json.dumps(report,indent=2))
record()
try:
 for m in models:
  label=f"{m['policy']}_{m['seed']}";out=p/'results'/label;print('START',label,flush=True);t=time.time()
  cmd=[sys.executable,str(p/'cpu_entry.py'),str(snap/'experiments/sensitivity_20261030/evaluate_v4_guarded.py'),'--scenario',str(scenario),'--output-dir',str(out),'--checkpoint',m['checkpoint'],'--batch-size','2','--max-concurrent-open-orders','6','--enable-delivery-viability','--no-cuda']
  with (p/(label+'.log')).open('w') as log:subprocess.run(cmd,cwd=snap,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
  a=json.loads((out/'audit.json').read_text());e=json.loads((out/'eval.json').read_text());g=json.loads((out/'completion_guard.json').read_text())
  assert a['samples']==a['hard_valid']==2 and a['unfulfilled_total']==0
  assert g['version']==1 and g['failed_recoveries']==0 and e['run']['device']=='cpu'
  assert all(math.isfinite(v) for v in e['aggregate'].values() if isinstance(v,(int,float)))
  assert sum(1 for _ in (out/'routes.jsonl').open())==2
  assert f"Restored ablation policy: {m['policy']}" in (p/(label+'.log')).read_text()
  rows.append({'seed':m['seed'],'policy':m['policy'],'samples':2,'hard_valid':2,'unfulfilled':0,'finite_metrics':True,'cost_version':4,'guard_version':1,'policy_restored':True,'seconds':time.time()-t,'command':cmd});record();print('PASS',label,round(time.time()-t,2),'seconds',flush=True)
 report['status']='passed'
except BaseException as exc:report['status']='failed';report['error']=repr(exc);raise
finally:report['elapsed_seconds']=time.time()-start;record()
