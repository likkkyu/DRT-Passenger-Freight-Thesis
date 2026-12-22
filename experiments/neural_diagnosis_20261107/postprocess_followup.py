"""Matched bounded postprocessing on neural AND strict-insertion starts.

Development-only selection. Phase-summed times are explicitly not measured
integrated latency. The same repair/short-LNS code and budgets apply to controls.
"""
from return_counterfactual import ROOT,torch,Config,SNAP,RouteEngine,split_actions,repair,SearchTimeout,audit,audit_config,parameters
from pathlib import Path
import json,time,signal,random,hashlib
from search import solve
from replay import MCVRPPDTW,sample_to_batch
P=Path(__file__).resolve().parent


def main():
 out=P/'matched_postprocess_followup4_v1';out.mkdir(exist_ok=False);started=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('120s matched short postprocessing')));signal.alarm(120)
 source=ROOT/'experiments/hard4_admission_20261106/followup_dev4_seed660611.pt';data=torch.load(source,map_location='cpu',weights_only=False)['data'];profile=json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text());Config.set_normalization_profile(50,profile);c=parameters(Config)
 starts=[]
 for variant in ['fast_native','fast_service']:
  directory=P/f'{variant}_followup4_v1';assert json.loads((directory/'report.json').read_text())['status']=='completed'
  for file in sorted(directory.glob('*_*.json')):
   d=json.loads(file.read_text());spec=d['model']
   for r in d['rows']:starts.append(dict(method=variant,policy=spec['policy'],seed=spec['seed'],instance=r['instance'],actions=r['actions'],initial_seconds=r['inference_seconds'],source=str(file.relative_to(ROOT))))
 for i in range(4):
  f=ROOT/f'experiments/hard4_lns_20261106/followup_dev4_v1/initial_{i}.json';r=json.loads(f.read_text());starts.append(dict(method='strict_insertion',policy=None,seed=None,instance=i,actions=r['actions'],initial_seconds=r['seconds'],source=str(f.relative_to(ROOT))))
 assert len(starts)==52
 plan=dict(scope='matched development postprocessing; all 52 starts retained, no new held-out data; phase-summed latency only',starts=[{k:v for k,v in s.items() if k!='actions'} for s in starts],repair_seconds_limit=1.,LNS_search_seconds=.5,LNS_max_iterations=1000,postprocess_search_seed=1234,total_timeout_seconds=120,weights_changed=False,physical_config=c,normalization_profile=profile,source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),ROOT/'experiments/hard4_lns_20261106/search.py',ROOT/'experiments/hard4_lns_20261106/route_engine.py']})
 (out/'plan.json').write_text(json.dumps(plan,indent=2));rows=[];report=dict(status='running',scope=plan['scope'],rows=rows)
 def save():report['seconds']=time.monotonic()-started;(out/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  for i,s in enumerate(starts):
   sample=data[s['instance']];initial_routes=split_actions(s['actions'],50);engine=RouteEngine(sample,c,profile);original=engine.cost(initial_routes);assert original is not None
   assigned={node for r in initial_routes for node in r if node<=50};pool=set(range(1,51))-assigned;begin=time.monotonic()
   try:repaired=repair(engine,initial_routes,pool,random.Random(1234),begin+1.,regret=True);partial=False
   except SearchTimeout:repaired=initial_routes;partial=True
   repair_seconds=time.monotonic()-begin;repair_actions=engine.actions(repaired);a=audit(sample,repair_actions,audit_config(c,50,9));assert not a['violations'] and not a['unfulfilled']
   rc=engine.cost(repaired);assert rc is not None and rc['completed']>=original['completed']
   # Independent run/cache starts from original, never from the repair result.
   le=RouteEngine(sample,c,profile);lns=solve(le,initial_routes,1234,.5,1000)
   b=audit(sample,lns['actions'],audit_config(c,50,9));assert not b['violations'] and not b['unfulfilled'];assert lns['cost']['objective']<=original['objective']+1e-8
   replay_errors=[]
   for actions,cost in [(repair_actions,rc),(lns['actions'],lns['cost'])]:
    with torch.no_grad():j,details=MCVRPPDTW.get_costs(sample_to_batch(sample),torch.tensor([actions],dtype=torch.long),return_details=True)
    error=abs(float(j)-cost['objective']);raw_error=abs(float(details['total_cost_raw'])-cost['raw_cost']);assert error<.02 and raw_error<.02;replay_errors.append(dict(objective_error=error,raw_error=raw_error))
   rows.append(dict(start={k:v for k,v in s.items() if k!='actions'},initial_cost=original,repair=dict(actions=repair_actions,audit=a,cost=rc,seconds=repair_seconds,partial_discarded=partial,phase_sum_seconds=s['initial_seconds']+repair_seconds),short_LNS=dict(lns,audit=b,phase_sum_seconds=s['initial_seconds']+lns['seconds']),tensor_cost_replay_errors=replay_errors));save();print('POST',i+1,'/52',s['method'],s['policy'],s['seed'],s['instance'],'served',original['completed'],'repair',rc['completed'],'shortLNS',b['completed'],flush=True)
  report['status']='passed'
 except BaseException as exc:report.update(status='failed',error=repr(exc));raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
