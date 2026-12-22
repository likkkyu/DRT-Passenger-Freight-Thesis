"""CPU-only preflight. Parent uses standard library; each worker sets one torch thread."""
import os,sys,json,subprocess,time,math,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent;snap=p/'snapshot';scenario=p/'scenarios/preflight_n50_seed617503.pt';models=json.loads((p/'MODEL_MANIFEST.json').read_text())
report={'scope':'CPU plumbing validation only, not paper performance evidence','status':'running','scenario_sha256':hashlib.sha256(scenario.read_bytes()).hexdigest(),'samples_per_model':2,'source_manifest':'SOURCE_MANIFEST.json','rows':[]};start=time.time()
def record():(p/'SERIAL_PREFLIGHT_REPORT.json').write_text(json.dumps(report,indent=2))
record()
try:
 for m in models:
  label=f"{m['policy']}_{m['seed']}";out=p/('direct_probe' if label=='learned_1234' else 'serial_results')/label;log=p/('direct_probe_learned_1234.log' if label=='learned_1234' else 'serial_'+label+'.log');t=time.time();reused=out.exists()
  assert hashlib.sha256(Path(m['checkpoint']).read_bytes()).hexdigest()==m['sha256']
  cmd=[sys.executable,str(p/'cpu_entry.py'),str(snap/'experiments/sensitivity_20261030/evaluate_v4_guarded.py'),'--scenario',str(scenario),'--output-dir',str(out),'--checkpoint',m['checkpoint'],'--batch-size','2','--max-concurrent-open-orders','6','--enable-delivery-viability','--no-cuda']
  print('CHECK' if reused else 'RUN',label,flush=True)
  if not reused:
   with log.open('w') as stream:subprocess.run(cmd,cwd=snap,env=dict(os.environ,PYTHONUNBUFFERED='1'),stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=180)
  a=json.loads((out/'audit.json').read_text());e=json.loads((out/'eval.json').read_text());g=json.loads((out/'completion_guard.json').read_text());meta=json.loads((out/'scenario.json').read_text())
  assert a['samples']==a['hard_valid']==2 and a['unfulfilled_total']==0 and g['failed_recoveries']==0 and g['version']==1
  assert e['run']['device']=='cpu' and e['run']['checkpoint']==m['checkpoint'] and meta['sha256']==report['scenario_sha256']
  assert all(math.isfinite(v) for v in e['aggregate'].values() if isinstance(v,(int,float)))
  assert sum(1 for _ in (out/'routes.jsonl').open())==2 and f"Restored ablation policy: {m['policy']}" in log.read_text()
  report['rows'].append({'seed':m['seed'],'policy':m['policy'],'samples':2,'hard_valid':2,'unfulfilled':0,'finite_metrics':True,'cost_version':4,'guard_version':1,'policy_restored':True,'device':'cpu','reused_verified_probe':reused,'seconds':time.time()-t,'command':cmd});record();print('PASS',label,flush=True)
 report['status']='passed'
except BaseException as exc:report['status']='failed';report['error']=repr(exc);raise
finally:report['elapsed_seconds']=time.time()-start;record()
