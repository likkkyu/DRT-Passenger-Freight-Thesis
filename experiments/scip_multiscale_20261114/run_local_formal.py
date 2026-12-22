"""Resumable local N25/N50/N100 formal launcher; no automatic retries."""
from pathlib import Path
import argparse,json,subprocess,sys,time
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
SIZES=(25,50,100)
def completed(path):
 try:return json.loads((path/'report.json').read_text()).get('status')=='completed'
 except Exception:return False
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);a=ap.parse_args();out=Path(a.output).resolve();plan=out/'plan.json';status_path=out/'LOCAL_RUN_STATUS.json'
 def status(stage,**kw):status_path.write_text(json.dumps(dict(stage=stage,updated=time.strftime('%Y-%m-%dT%H:%M:%S%z'),**kw),indent=2))
 if not plan.exists():
  if out.exists():raise RuntimeError('Existing output without frozen plan; refuse ambiguous resume')
  subprocess.run([sys.executable,str(P/'freeze_and_generate.py'),'--output',str(out),'--samples-per-size','30','--scip-seconds','300','--seed-base','2026111500','--approved'],check=True)
 frozen=json.loads(plan.read_text())
 if frozen['samples_per_size']!=30 or frozen['scip_seconds']!=300:raise RuntimeError('Frozen protocol differs from local launcher')
 results=out/'results';results.mkdir(exist_ok=True)
 for n in SIZES:
  for start in range(0,30,5):
   end=min(30,start+5);dest=results/f'drl_n{n}_{start:02d}_{end:02d}'
   if dest.exists():
    if completed(dest):continue
    raise RuntimeError(f'Existing incomplete/failed DRL shard requires review: {dest}')
   status('running_DRL',graph_size=n,start=start,end=end)
   subprocess.run([sys.executable,str(P/'evaluate_drl.py'),'--plan',str(plan),'--size',str(n),'--start',str(start),'--end',str(end),'--output',str(dest),'--device','cpu','--timeout','21600'],check=True)
  for i in range(30):
   dest=results/f'scip_n{n}_{i:02d}'
   if dest.exists():
    if completed(dest):continue
    raise RuntimeError(f'Existing incomplete/failed SCIP shard requires review: {dest}')
   status('running_SCIP',graph_size=n,instance=i)
   subprocess.run([sys.executable,str(P/'evaluate_scip.py'),'--plan',str(plan),'--size',str(n),'--start',str(i),'--end',str(i+1),'--output',str(dest),'--timeout','1800'],check=True)
 status('local_three_sizes_completed',remaining='N200 not run')
 print('LOCAL FORMAL N25/N50/N100 COMPLETED',flush=True)
if __name__=='__main__':main()
