"""New paired window scenarios, all three frozen learned-policy seeds."""
import hashlib,json,math,os,subprocess,sys,time
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1];A=ROOT/'experiments/evaluation_alignment_20261103'
def main():
 assert json.loads((P/'unified_models_500/status.json').read_text())['status']=='completed'
 out=P/'sensitivity_confirmation_v1';out.mkdir(exist_ok=False);started=time.monotonic()
 models=[m for m in json.loads((A/'MODEL_MANIFEST.json').read_text()) if m['policy']=='learned']
 plan=dict(scope='fresh paired confirmation of prespecified passenger pickup window contrast; fixed learned policies, no training or tuning',samples=200,seed=991843,windows=[.5,1.5],models=models,total_limit_seconds=1800,per_evaluation_limit_seconds=300,scenario_sha256={})
 for width in plan['windows']:
  scenario=P/f'confirmation_window_{width}_seed991843.pt'
  subprocess.run([sys.executable,str(A/'snapshot/experiments/sensitivity_20261030/scenarios.py'),'--output',str(scenario),'--samples','200','--seed','991843','--graph-size','50','--ratio','.6','--tw',str(width)],check=True,timeout=120)
  plan['scenario_sha256'][str(width)]=hashlib.sha256(scenario.read_bytes()).hexdigest()
 (out/'plan.json').write_text(json.dumps(plan,indent=2));report=dict(status='running',rows=[])
 def save():(out/'status.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  for model in models:
   assert hashlib.sha256(Path(model['checkpoint']).read_bytes()).hexdigest()==model['sha256']
   for width in plan['windows']:
    label=f"learned_{model['seed']}_tw{width}";dest=out/label;scenario=P/f'confirmation_window_{width}_seed991843.pt';remaining=1800-(time.monotonic()-started);assert remaining>0
    cmd=[sys.executable,str(A/'cpu_entry.py'),str(A/'evaluate_normalized.py'),'--scenario',str(scenario),'--output-dir',str(dest),'--checkpoint',model['checkpoint'],'--batch-size','16','--max-concurrent-open-orders','6','--enable-delivery-viability','--no-cuda']
    print('RUN',label,'200 cases',flush=True)
    with (out/(label+'.log')).open('w') as f:subprocess.run(cmd,cwd=A/'snapshot',stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONUNBUFFERED='1'),check=True,timeout=min(300,remaining))
    audit=json.loads((dest/'audit.json').read_text());metrics=json.loads((dest/'eval.json').read_text())
    assert audit['samples']==audit['hard_valid']==200 and audit['unfulfilled_total']==0
    assert json.loads((dest/'completion_guard.json').read_text())['failed_recoveries']==0
    assert all(math.isfinite(v) for v in metrics['aggregate'].values() if isinstance(v,(int,float)))
    report['rows'].append(dict(seed=model['seed'],window=width,aggregate=metrics['aggregate'],audit=audit));save();print('DONE',label,flush=True)
  report['status']='completed'
 except BaseException as exc:report.update(status='failed',error=repr(exc));raise
 finally:report['seconds']=time.monotonic()-started;save()
if __name__=='__main__':main()
