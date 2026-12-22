"""Bounded 2x2 correctness preflight; deliberately not a performance benchmark."""
import hashlib, json, math, sys, time
from pathlib import Path
import torch
torch.set_num_threads(1)
from sa_isolated import TracedSA, FixedTwoOptSA, SNAP, Config, source
sys.path.insert(0,str(SNAP/'experiments/sensitivity_20261030'))
from timing_candidate import install
from completion_guard import install as install_guard
install(); install_guard()

p=Path(__file__).resolve().parent
out=p/'sa_factorial_results'
out.mkdir(exist_ok=False)
scenario=p/'scenarios/preflight_n50_seed617503.pt'
bundle=torch.load(scenario,map_location='cpu',weights_only=False)
Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
assert Config.PASSENGER_MAX_RIDE_TIME_MINUTES==bundle['meta']['total_ride_minutes']
manifest=json.loads((p/'SOURCE_MANIFEST.json').read_text())
root=p.parent.parent
checks={r['path']: hashlib.sha256((root/r['path']).read_bytes()).hexdigest()==r['sha256'] for r in manifest if r['path'] in ('sa_mcvrppdtw.py','ga_mcvrppdtw.py','baseline_utils.py')}
assert len(checks)==3 and all(checks.values()),checks
report={'scope':'correctness preflight only; not paper performance evidence','status':'running','scenario_sha256':hashlib.sha256(scenario.read_bytes()).hexdigest(),'source_unchanged':checks,'iterations':20,'cost_version':4,'guard_version':1,'rows':[]}
def save(): (out/'report.json').write_text(json.dumps(report,indent=2))
save()
try:
 for i,sample in enumerate(bundle['data']):
  for name,cls in [('original',TracedSA),('fixed',FixedTwoOptSA)]:
   for mode in ('pax_lex','objective'):
    label=f'{i}_{name}_{mode}'; start=time.monotonic()
    print('RUN',label,flush=True)
    solver=cls(iterations=20,initial_temperature=50,cooling_rate=.995,num_vehicles=Config.get_default_num_vehicles(50),seed=1234+i,eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),allow_reject=True,scoring_mode=mode,trace_path=out/(label+'.jsonl'))
    info=solver.solve(sample)
    audit=info['independent_audit']
    candidates=[json.loads(line) for line in (out/(label+'.jsonl')).read_text().splitlines()]
    assert all(math.isfinite(c['search_score']) and math.isfinite(c['objective_cost']) for c in candidates)
    row=dict(instance=i,operator=name,scoring=mode,evaluations=solver.evaluations,seconds=time.monotonic()-start,objective=info['objective_cost'],audit=audit,candidate_hard_failures=sum(not c['independent_audit']['hard_valid'] for c in candidates),candidate_residual_cases=sum(c['independent_audit']['unfulfilled']>0 for c in candidates))
    report['rows'].append(row);save()
    print('DONE',label,'completed',audit['completed'],'residual',audit['unfulfilled'],'hard',audit['hard_valid'],flush=True)
    assert audit['hard_valid'],row
 report['status']='completed'
except BaseException as exc:
 report['status']='failed';report['error']=repr(exc);raise
finally: save()
