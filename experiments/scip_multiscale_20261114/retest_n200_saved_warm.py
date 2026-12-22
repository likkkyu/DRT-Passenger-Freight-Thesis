"""Retest saved N200 warm start with audit-aligned numerical tolerance."""
from common import *
import json, math, signal, time, traceback
P=Path(__file__).resolve().parent;OUT=P/'n200_warm_retest_v1'
SOURCE=P/'preflight_v4/development_n200.pt';WARM=P/'n200_warm_diagnostic_v1/warm_start.pt'
def main():
 if OUT.exists():raise FileExistsError(OUT)
 OUT.mkdir();started=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('N200 saved-warm retest limit')));signal.alarm(900)
 report=dict(status='running',scope='development-only saved-warm tolerance alignment retest',feasibility_tolerance=1e-4,scenario_sha256=sha256(SOURCE),warm_sha256=sha256(WARM))
 def save():report['wall_seconds']=time.monotonic()-started;(OUT/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  bundle=torch.load(SOURCE,map_location='cpu',weights_only=False);c,p=configure(200,bundle);sample=bundle['data'][0];start=torch.load(WARM,map_location='cpu',weights_only=False)
  a=audit(sample,start['actions'],audit_config(c,200,math.ceil(200/6)));assert not a['violations'] and not a['unfulfilled']
  solver=SelectiveSCIP(c,p,vehicles=math.ceil(200/6),time_limit=3,seed=1234,threads=1,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-4)
  result=solver.solve(sample,warm_actions=start['actions'],logfile=OUT/'scip.log');assert result['actions'] is not None
  final=audit(sample,result['actions'],audit_config(c,200,math.ceil(200/6)));assert not final['violations'] and not final['unfulfilled']
  report.update(status='passed',warm_audit=a,result=result,final_audit=final)
 except BaseException as exc:report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
