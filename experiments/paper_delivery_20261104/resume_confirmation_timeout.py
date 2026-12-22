"""One bounded administrative extension, only after the original time cap exits.

No algorithm, case, seed, evaluation budget or completed result is changed.
Scientific failures are fail-closed; completed tasks are never repeated.
"""
import concurrent.futures,hashlib,json,math,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];P=Path(__file__).resolve().parent;Q=P/'confirmation_v1'
def main():
 original=json.loads((Q/'status.json').read_text());plan=json.loads((Q/'plan.json').read_text())
 assert original['status']=='failed' and original['seconds']>=10700,'Original task must have exited at its administrative cap'
 assert 'TimeoutExpired' in original.get('error','') or 'AssertionError' in original.get('error',''),'Scientific or unknown failure requires diagnosis'
 assert len(original['model_rows'])==6
 for path,digest in plan['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
 resolved={};pending=[]
 for task in plan['tasks']:
  label=f"{task['instance']}_{task['seed']}_{task['method']}";folder=Q/'baselines'/label;result=folder/'result.json'
  if result.exists():
   row=json.loads(result.read_text());assert row['status']!='failed',('Worker failure must be diagnosed',label,row.get('error'))
   if row['status']=='completed':
    assert row['evaluations']==960 and row['solution']['independent_audit']['hard_valid'] and row['solution']['independent_audit']['unfulfilled']==0
    resolved[label]=str(result);continue
   trace=folder/'candidates.jsonl'
   if trace.exists():
    lines=trace.read_text().splitlines()
    for i,line in enumerate(lines):
     try:candidate=json.loads(line)
     except json.JSONDecodeError:
      assert i==len(lines)-1,'Only a final interrupted write may be incomplete';continue
     audit=candidate['audit'];assert audit['hard_valid'] and audit['unfulfilled']==0 and math.isfinite(candidate['objective'])
  pending.append(task)
 out=Q/'continuation_1';out.mkdir(exist_ok=False);started=time.monotonic()
 amendment=dict(reason='Administrative wall-clock estimate only; finish all predeclared cases after original watchdog. No use of scores to select cases or alter parameters.',additional_limit_seconds=3600,pending=pending,kept_completed=len(resolved),original_status_sha256=hashlib.sha256((Q/'status.json').read_bytes()).hexdigest(),original_plan_sha256=hashlib.sha256((Q/'plan.json').read_bytes()).hexdigest())
 (out/'amendment.json').write_text(json.dumps(amendment,indent=2))
 status=dict(status='running',model_rows=original['model_rows'],completed=list(resolved),resolved_result_paths=resolved)
 def save():(out/'status.json').write_text(json.dumps(status,indent=2))
 save()
 try:
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for start in range(0,len(pending),4):
    def run(task):
     label=f"{task['instance']}_{task['seed']}_{task['method']}";remaining=3600-(time.monotonic()-started);assert remaining>0
     print('RESUME',label,flush=True)
     with (out/(label+'.log')).open('w') as log:subprocess.run([sys.executable,str(P/'confirmation.py'),'--task',json.dumps(task),'--output',str(out/'baselines'/label)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=min(930,remaining))
     result=out/'baselines'/label/'result.json';row=json.loads(result.read_text());assert row['status']=='completed' and row['evaluations']==960
     return label,str(result)
    for label,result in pool.map(run,pending[start:start+4]):resolved[label]=result;status['completed'].append(label)
    save();print('TOTAL',len(resolved),'/192',flush=True)
  assert len(resolved)==192
  status['status']='completed'
 except BaseException as exc:status.update(status='failed',error=repr(exc));raise
 finally:status['seconds']=original['seconds']+time.monotonic()-started;save()
if __name__=='__main__':main()
