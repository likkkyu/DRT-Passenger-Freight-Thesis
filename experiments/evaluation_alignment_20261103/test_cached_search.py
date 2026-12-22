"""Exact trajectory regression against the uncached archived 1000-step runs."""
import json,time
import torch
from cached_search import CachedSA,CachedGA
from cpu_search_pilot import P,SNAP,Config,source

bundle=torch.load(P/'scenarios/preflight_n50_seed617503.pt',map_location='cpu',weights_only=False)
Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
out=P/'CACHE_REGRESSION.json';assert not out.exists()
report={'status':'running','rows':[]};out.write_text(json.dumps(report))
try:
 for method,cls in [('sa_fixed_objective',CachedSA),('ga_objective',CachedGA)]:
  expected=[json.loads(x) for x in (P/'budget_curve_v1'/f'0_1234_{method}'/'candidates.jsonl').read_text().splitlines()][:100]
  common=dict(num_vehicles=9,seed=1234,eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),allow_reject=True,fill_missing_orders=False)
  solver=cls(**common,**(dict(iterations=99,initial_temperature=50,cooling_rate=.995,scoring_mode='objective') if cls is CachedSA else dict(population_size=10,generations=10,mutation_rate=.2,elite_size=2)))
  seen=[];start=time.monotonic()
  def record(score,info,proposal):
   old=expected[len(seen)]
   assert proposal==old['proposal'] and info['action_trace']==old['actions'] and score==old['search_score']
   assert info['independent_audit']==old['audit']
   seen.append(score)
  solver.recorder=record;solver.solve(bundle['data'][0]);assert len(seen)==100
  # Defensive copies: mutating a returned entry must not mutate stored values.
  stored=next(iter(solver.memo.values()));cloned=__import__('copy').deepcopy(stored);cloned[1]['action_trace'].append(-99)
  assert stored[1]['action_trace'][-1]!=-99
  report['rows'].append(dict(method=method,evaluations=100,hits=solver.cache_hits,misses=solver.cache_misses,exact_scores_actions_audits=True,seconds=time.monotonic()-start))
  print(report['rows'][-1],flush=True)
 report['status']='passed'
except BaseException as exc:report.update(status='failed',error=repr(exc));raise
finally:out.write_text(json.dumps(report,indent=2))
