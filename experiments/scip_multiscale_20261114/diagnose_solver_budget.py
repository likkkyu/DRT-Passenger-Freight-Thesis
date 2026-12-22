"""Development-only 30 s SCIP budget diagnostic on one case per scale."""
from common import *
import json, math, signal, time, traceback
P=Path(__file__).resolve().parent;OUT=P/'solver_budget_30s_v1';SOURCE=P/'preflight_v4'
def main():
 if OUT.exists():raise FileExistsError(OUT)
 OUT.mkdir();started=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('Budget diagnostic 20 minute limit')));signal.alarm(1200)
 report=dict(status='running',scope='development-only solver budget selection; never formal test evidence',solver_seconds=30,feasibility_tolerance=1e-4,rows=[])
 def save():report['wall_seconds']=time.monotonic()-started;(OUT/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  for n in SIZES:
   bundle=torch.load(SOURCE/f'development_n{n}.pt',map_location='cpu',weights_only=False);c,p=configure(n,bundle);sample=bundle['data'][0]
   if n==200:
    start=torch.load(P/'n200_warm_diagnostic_v1/warm_start.pt',map_location='cpu',weights_only=False);init_seconds=436.9620057919965
   else:
    import strict_insertion as sm
    sm.C=c;sm.PROFILE=p;sm.lists=lists;sm.audit=audit;sm.scalar_cost=scalar_cost;sm.audit_config=audit_config
    begin=time.monotonic();start=sm.make_start(sample);init_seconds=time.monotonic()-begin;torch.save(start,OUT/f'n{n}_warm_start.pt')
   initial=scalar_cost(sample,start['actions'],c,p);a=audit(sample,start['actions'],audit_config(c,n,math.ceil(n/6)));assert not a['violations'] and not a['unfulfilled']
   solver=SelectiveSCIP(c,p,vehicles=math.ceil(n/6),time_limit=30,seed=1234,threads=1,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-4)
   result=solver.solve(sample,warm_actions=start['actions'],logfile=OUT/f'n{n}_scip.log');assert result['actions'] is not None
   final=audit(sample,result['actions'],audit_config(c,n,math.ceil(n/6)));assert not final['violations'] and not final['unfulfilled']
   row=dict(graph_size=n,insertion_seconds=init_seconds,initial_objective=initial['objective'],initial_completed=a['completed'],result=result,final_audit=final,objective_improvement=initial['objective']-result['replayed']['objective'])
   report['rows'].append(row);save();print('N',n,'status',result['status'],'nodes',result['nodes'],'initial',round(initial['objective'],4),'final',round(result['replayed']['objective'],4),'dual',result['dual_bound'],'gap',result['gap'],flush=True)
  report['status']='passed'
 except BaseException as exc:report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
