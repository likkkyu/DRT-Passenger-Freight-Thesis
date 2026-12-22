"""Restore identical evaluation semantics on the existing 500-case reference set."""
import hashlib,json,math,os,subprocess,sys,time
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1];A=ROOT/'experiments/evaluation_alignment_20261103'
def main():
 out=P/'unified_models_500';out.mkdir(exist_ok=False)
 scenario=P/'reference_n50_seed917531.pt'
 subprocess.run([sys.executable,str(A/'snapshot/experiments/sensitivity_20261030/scenarios.py'),'--output',str(scenario),'--samples','500','--seed','917531','--graph-size','50','--ratio','.6'],check=True,timeout=120)
 models=json.loads((A/'MODEL_MANIFEST.json').read_text());started=time.monotonic()
 report=dict(status='running',scope='previously evaluated reference distribution; unified v4/guard1/checkpoint normalization; not a fresh confirmation holdout',scenario_sha256=hashlib.sha256(scenario.read_bytes()).hexdigest(),models=models,rows=[],per_model_limit_seconds=600,total_limit_seconds=3600)
 def save():(out/'status.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  for model in models:
   label=f"{model['policy']}_{model['seed']}";start=time.monotonic();assert hashlib.sha256(Path(model['checkpoint']).read_bytes()).hexdigest()==model['sha256']
   cmd=[sys.executable,str(A/'cpu_entry.py'),str(A/'evaluate_normalized.py'),'--scenario',str(scenario),'--output-dir',str(out/label),'--checkpoint',model['checkpoint'],'--batch-size','16','--max-concurrent-open-orders','6','--enable-delivery-viability','--no-cuda']
   print('RUN',label,'500 cases CPU',flush=True)
   remaining=3600-(time.monotonic()-started);assert remaining>0
   with (out/(label+'.log')).open('w') as log:subprocess.run(cmd,cwd=A/'snapshot',stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONUNBUFFERED='1'),check=True,timeout=min(600,remaining))
   audit=json.loads((out/label/'audit.json').read_text());metrics=json.loads((out/label/'eval.json').read_text());guard=json.loads((out/label/'completion_guard.json').read_text())
   assert audit['samples']==audit['hard_valid']==500 and audit['unfulfilled_total']==guard['failed_recoveries']==0
   assert all(math.isfinite(v) for v in metrics['aggregate'].values() if isinstance(v,(int,float)))
   assert sum(1 for _ in (out/label/'routes.jsonl').open())==500
   report['rows'].append(dict(model=label,seconds=time.monotonic()-start,audit=audit,aggregate=metrics['aggregate'],command=cmd));save();print('DONE',label,flush=True)
  report['status']='completed'
 except BaseException as exc:report.update(status='failed',error=repr(exc));raise
 finally:report['seconds']=time.monotonic()-started;save()
if __name__=='__main__':main()
