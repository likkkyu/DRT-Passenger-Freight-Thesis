"""Physical monotonicity check on fixed plans, not heuristic performance.

Rejection tokens encode earliest-unstarted IDs, so their identity can change
when deadlines change. Canonicalize the OFFLINE physical tours first, then
decline remaining IDs at the end. Never replay changed rejection identities as
if they were the same accepted set.
"""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/hard4_confirmation_20261106'))
from common import *
sys.path.insert(0,str(ROOT/'experiments/hard4_lns_20261106'))
from route_engine import RouteEngine,split_actions
P=Path(__file__).resolve().parent


def main():
 out=P/'window_v1';protocol=json.loads((out/'protocol.json').read_text());base=torch.load(protocol['base_scenario'],map_location='cpu',weights_only=False)['data']
 assert hashlib.sha256(Path(protocol['base_scenario']).read_bytes()).hexdigest()==protocol['base_sha256']
 endpoints={e['window_multiplier']:torch.load(e['scenario'],map_location='cpu',weights_only=False)['data'] for e in protocol['endpoints']}
 neural=Path(protocol['base_outputs_reused']['neural']);report=json.loads((neural/'report.json').read_text());assert report['status']=='completed'
 rows=[]
 for spec in protocol['models']:
  label=f"{spec['policy']}_{spec['seed']}";observed=json.loads((neural/f'{label}.json').read_text())['rows'];assert len(observed)==32
  for i,row in enumerate(observed):
   engine=RouteEngine(base[i],C,PROFILE);routes=split_actions(row['actions'],50);canonical=engine.actions(routes)
   original=audit(base[i],canonical,audit_config(C,50,9));assert not original['violations'] and original['unfulfilled']==0
   initial=engine.cost(routes);assert initial is not None and abs(initial['objective']-row['objective'])<.02
   widened=audit(endpoints[1.5][i],canonical,audit_config(C,50,9));assert not widened['violations'] and widened['unfulfilled']==0
   widecost=RouteEngine(endpoints[1.5][i],C,PROFILE).cost(routes);assert widecost is not None
   assert max(abs(initial[k]-widecost[k]) for k in initial if isinstance(initial[k],(int,float)))<1e-7
   narrowed=audit(endpoints[.5][i],canonical,audit_config(C,50,9))
   rows.append(dict(model=label,instance=i,widened_plan_hard_valid=True,widened_same_objective=True,narrowed_original_plan_hard_valid=not narrowed['violations'] and narrowed['unfulfilled']==0,narrowed_violation_kinds=sorted({x['kind'] for x in narrowed['violations']})))
 result=dict(status='passed',scope='physical feasibility/cost of fixed existing plans under changed passenger pickup deadlines; not new neural/LNS response results or an optimality proof',base_plans_checked=len(rows),all_base_plans_still_feasible_and_cost_identical_when_widened=True,base_plans_invalid_under_narrow_window=sum(not r['narrowed_original_plan_hard_valid'] for r in rows),canonicalization='retain all actual physical tours/accepted IDs; pre-execution declines serialized at end to prevent deadline-dependent reject-token identity changes',rows=rows)
 (out/'NESTED_FEASIBILITY_CHECK.json').write_text(json.dumps(result,indent=2));print('PASS',len(rows),'fixed plans remain feasible and same-cost after widening;',result['base_plans_invalid_under_narrow_window'],'would violate narrowed windows. No new model evaluations.',flush=True)
if __name__=='__main__':main()
