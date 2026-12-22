"""Six tiny independent CPU runs, with unchanged-action and cost checks."""
import json,os,subprocess,sys,time
from pathlib import Path
P=Path(__file__).resolve().parent
out=P/'normalized_models'
out.mkdir(exist_ok=False)
report=dict(status='running',scope='two-instance normalization regression, not paper results',rows=[])
def save():(out/'report.json').write_text(json.dumps(report,indent=2))
save();start=time.monotonic()
try:
 replay=json.loads((P/'cpu_search_pilot_results_v3/report.json').read_text())['model_cost_replay']
 for m in json.loads((P/'MODEL_MANIFEST.json').read_text()):
  label=f"{m['policy']}_{m['seed']}";dest=out/label
  cmd=[sys.executable,str(P/'cpu_entry.py'),str(P/'evaluate_normalized.py'),'--scenario',str(P/'scenarios/preflight_n50_seed617503.pt'),'--output-dir',str(dest),'--checkpoint',m['checkpoint'],'--batch-size','2','--max-concurrent-open-orders','6','--enable-delivery-viability','--no-cuda']
  print('RUN',label,flush=True)
  with (out/(label+'.log')).open('w') as stream:subprocess.run(cmd,cwd=P/'snapshot',env=dict(os.environ,PYTHONUNBUFFERED='1'),stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=90)
  old=P/('direct_probe' if label=='learned_1234' else 'serial_results')/label
  def actions(d):return [json.loads(line)['actions'] for line in (d/'routes.jsonl').read_text().splitlines()]
  assert actions(old)==actions(dest)
  metrics=json.loads((dest/'eval.json').read_text())['aggregate'];a=json.loads((dest/'audit.json').read_text())
  expected=next(x for x in replay if x['model']==label)
  err=abs(metrics['train_cost_mean']-expected['canonical_objective_mean'])
  assert err<.02 and a['hard_valid']==a['samples']==2 and a['unfulfilled_total']==0
  assert json.loads((dest/'completion_guard.json').read_text())['failed_recoveries']==0
  report['rows'].append(dict(model=label,actions_unchanged=True,canonical_objective_mean=metrics['train_cost_mean'],replay_error=err,hard_valid=2,unfulfilled=0,command=cmd));save()
  print('PASS',label,flush=True)
 report['status']='passed'
except BaseException as exc:report['status']='failed';report['error']=repr(exc);raise
finally:report['elapsed_seconds']=time.monotonic()-start;save()
