"""Evaluate deterministic strict insertion plus one-thread SCIP on a shard."""
from common import *
import argparse, math, platform, signal, time, traceback
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--size',type=int,choices=SIZES,required=True);ap.add_argument('--start',type=int,default=0);ap.add_argument('--end',type=int);ap.add_argument('--output',required=True);ap.add_argument('--timeout',type=int,default=86400);a=ap.parse_args()
 plan=json.loads(Path(a.plan).read_text());n=a.size;sc=plan['scenarios'][str(n)];scenario=Path(sc['path']);out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 if sha256(scenario)!=sc['sha256']:raise ValueError('Frozen scenario hash mismatch')
 bundle=torch.load(scenario,map_location='cpu',weights_only=False);end=len(bundle['data']) if a.end is None else a.end
 if not 0<=a.start<end<=len(bundle['data']) or a.timeout<=0:raise ValueError('Invalid finite shard')
 c,p=configure(n,bundle);signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('SCIP shard timeout')));signal.alarm(a.timeout);started=time.monotonic()
 report=dict(status='running',method='strict_insertion_plus_SCIP',graph_size=n,start=a.start,end=end,host=platform.platform(),scenario_sha256=sc['sha256'],solver_seconds=plan['scip_seconds'],threads=1,feasibility_tolerance=plan['scip_feasibility_tolerance'],rows=[])
 def save():report['wall_seconds']=time.monotonic()-started;(out/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  # Cost replay uses the same isolated dispatch-clock/timing semantics as the
  # neural evaluator.  These patches do not alter the SCIP model or routes.
  install_deployment_patches()
  import strict_insertion as sm;sm.C=c;sm.PROFILE=p;sm.lists=lists;sm.audit=audit;sm.scalar_cost=scalar_cost;sm.audit_config=audit_config
  for i in range(a.start,end):
   sample=bundle['data'][i];begin=time.monotonic();initial=sm.make_start(sample);insertion_seconds=time.monotonic()-begin;initial_checked=verify_actions(sample,initial['actions'],n,c,p)
   solver=SelectiveSCIP(c,p,vehicles=math.ceil(n/6),time_limit=plan['scip_seconds'],seed=plan['scip_seed'],threads=1,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=plan['scip_feasibility_tolerance'])
   begin=time.monotonic();result=solver.solve(sample,warm_actions=initial['actions'],logfile=out/f'instance_{i}_scip.log');solver_external=time.monotonic()-begin
   if result['actions'] is None:raise RuntimeError('No SCIP incumbent despite audited warm start')
   begin=time.monotonic();final=verify_actions(sample,result['actions'],n,c,p);audit_seconds=time.monotonic()-begin
   row=dict(instance=i,insertion_seconds=insertion_seconds,initial=initial_checked,solver_external_seconds=solver_external,result=result,final=final,final_audit_seconds=audit_seconds,objective_improvement=initial_checked['cost']['objective']-final['cost']['objective']);report['rows'].append(row);(out/f'instance_{i}.json').write_text(json.dumps(row,indent=2));save();print('SCIP',n,i+1,'/',end,'status',result['status'],'served',final['audit']['completed'],'J',round(final['cost']['objective'],4),'gap',result['gap'],flush=True)
  report['status']='completed'
 except BaseException as exc:report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()

