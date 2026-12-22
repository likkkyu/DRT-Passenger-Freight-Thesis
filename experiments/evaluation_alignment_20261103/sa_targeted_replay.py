"""Force the singleton-loss trigger through the actual guarded evaluator."""
import json,sys
from pathlib import Path
import torch
torch.set_num_threads(1)
from sa_isolated import TracedSA,FixedTwoOptSA,SNAP,Config,source
sys.path.insert(0,str(SNAP/'experiments/sensitivity_20261030'))
from timing_candidate import install
from completion_guard import install as install_guard
install();install_guard()
p=Path(__file__).resolve().parent
bundle=torch.load(p/'scenarios/preflight_n50_seed617503.pt',map_location='cpu',weights_only=False)
Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
routes=[[0],list(range(1,49)),[49]]
rows=[]
for name,cls in [('original',TracedSA),('fixed',FixedTwoOptSA)]:
 solver=cls(iterations=0,initial_temperature=50,cooling_rate=.995,num_vehicles=9,seed=0,hard_constraint_mode='strict',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),scoring_mode='objective')
 candidate=solver.two_opt(routes)
 score,info,_=solver.evaluate_cost(bundle['data'][0],candidate)
 missing=sorted(set(range(50))-set(x for r in candidate for x in r))
 rows.append(dict(operator=name,missing_after_operator=missing,score=score,actions=info['action_trace'],audit=info['independent_audit']))
 assert info['independent_audit']['hard_valid']
assert rows[0]['missing_after_operator']==[0,49] and rows[1]['missing_after_operator']==[]
(p/'SA_TARGETED_REPLAY.json').write_text(json.dumps(dict(scope='forced correctness trigger; not performance evidence',rows=rows),indent=2))
print([(r['operator'],r['missing_after_operator'],r['audit']['unfulfilled']) for r in rows])
