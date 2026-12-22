"""One saved development instance; select a defensible N200 SCIP cutoff."""
from common import *
import argparse,json,math,signal,time,traceback
P=Path(__file__).resolve().parent
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--seconds',type=int,required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
 if a.seconds<=0:raise ValueError('Finite positive budget required')
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False);source=P/'preflight_v4/development_n200.pt';warm=P/'n200_warm_diagnostic_v1/warm_start.pt';started=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('N200 budget diagnostic timeout')));signal.alarm(a.seconds+600)
 report=dict(status='running',scope='development-only N200 solver cutoff diagnosis',solver_seconds=a.seconds,scenario_sha256=sha256(source),warm_sha256=sha256(warm))
 def save():report['wall_seconds']=time.monotonic()-started;(out/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  bundle=torch.load(source,map_location='cpu',weights_only=False);c,p=configure(200,bundle);sample=bundle['data'][0];start=torch.load(warm,map_location='cpu',weights_only=False);install_deployment_patches();initial=verify_actions(sample,start['actions'],200,c,p)
  solver=SelectiveSCIP(c,p,vehicles=math.ceil(200/6),time_limit=a.seconds,seed=1234,threads=1,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-4);begin=time.monotonic();result=solver.solve(sample,warm_actions=start['actions'],logfile=out/'scip.log');external=time.monotonic()-begin;final=verify_actions(sample,result['actions'],200,c,p)
  report.update(status='passed',initial=initial,result=result,external_seconds=external,final=final,objective_improvement=initial['cost']['objective']-final['cost']['objective'])
 except BaseException as exc:report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
