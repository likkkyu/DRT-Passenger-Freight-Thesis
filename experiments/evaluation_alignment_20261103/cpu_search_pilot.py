"""Equal-evaluation CPU pilot, never a final benchmark or tuning exercise."""
import hashlib,json,math,signal,sys,time
from pathlib import Path
import torch
torch.set_num_threads(1)
from sa_isolated import FixedTwoOptSA, SNAP, Config, source
import ga_mcvrppdtw as ga
from baseline_utils import sample_to_batch
from problem_mcvrptw_v2 import MCVRPPDTW
from route_audit import audit
sys.path.insert(0,str(SNAP/'experiments/sensitivity_20261030'))
from timing_candidate import install
from completion_guard import install as install_guard,STATS
install();install_guard()
P=Path(__file__).resolve().parent
OUT=P/(sys.argv[1] if len(sys.argv)>1 else 'cpu_search_pilot_results')

def fail_timeout(signum,frame):raise TimeoutError('CPU pilot fixed timeout reached')
signal.signal(signal.SIGALRM,fail_timeout)

def audit_config():
 return dict(start=Config.OPERATION_START,end=Config.OPERATION_END,area=Config.AREA_SIZE,speed=Config.VEHICLE_SPEED,trip=Config.MAX_TRIP_TIME,service=Config.SERVICE_TIME,min_dispatch=4,hard_cargo=Config.HARD_CARGO_PICKUP_TIMEWINDOW,ride=Config.PASSENGER_MAX_RIDE_TIME_MINUTES/60,excess=Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES/60,max_open=6,vehicles=9)

class PilotSA(FixedTwoOptSA):
 def evaluate_cost(self,sample,routes):
  score,info,repaired=super().evaluate_cost(sample,routes)
  self.recorder(score,info,routes)
  return score,info,repaired

class PilotGA(ga.GeneticAlgorithmSolver):
 def evaluate_chromosome(self,sample,chromosome):
  captured={};original=ga.evaluate_order_routes
  def capture(*a,**kw):
   result=original(*a,**kw);captured['actions']=result[2][0].tolist();return result
  ga.evaluate_order_routes=capture
  try:score,info=super().evaluate_chromosome(sample,chromosome)
  finally:ga.evaluate_order_routes=original
  a=audit(sample,captured['actions'],audit_config())
  a['hard_valid']=not any(v['kind']!='min_dispatch' for v in a['violations'])
  info.update(action_trace=captured['actions'],independent_audit=a)
  self.recorder(score,info,chromosome)
  return score,info

def main():
 OUT.mkdir(exist_ok=False)
 scenario=P/'scenarios/preflight_n50_seed617503.pt'
 bundle=torch.load(scenario,map_location='cpu',weights_only=False)
 canonical_profile=json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text())
 Config.set_normalization_profile(50,canonical_profile)
 Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
 assert Config.PASSENGER_MAX_RIDE_TIME_MINUTES==bundle['meta']['total_ride_minutes']
 manifest=json.loads((P/'SOURCE_MANIFEST.json').read_text())
 assert all(hashlib.sha256((SNAP/r['path']).read_bytes()).hexdigest()==r['sha256'] for r in manifest)
 report=dict(scope='CPU pilot; development instances; no population inference or final paper ranking',status='running',scenario_sha256=hashlib.sha256(scenario.read_bytes()).hexdigest(),cost_version=4,guard_version=1,search_seeds=[1234,4321],evaluations_per_run=100,run_timeout_seconds=90,total_timeout_seconds=600,model_cost_replay=[],rows=[])
 def save(): (OUT/'report.json').write_text(json.dumps(report,indent=2))
 started=time.monotonic();save()
 try:
  # Replay the exact neural actions through the baseline's cost implementation.
  # No neural forward pass or model loading is needed for this consistency gate.
  for m in json.loads((P/'MODEL_MANIFEST.json').read_text()):
   label=f"{m['policy']}_{m['seed']}"
   d=P/('direct_probe' if label=='learned_1234' else 'serial_results')/label
   rows=[json.loads(line) for line in (d/'routes.jsonl').read_text().splitlines()]
   costs=[];raw=[];legacy_costs=[]
   for sample,row in zip(bundle['data'],rows):
    Config.set_normalization_profile(50,canonical_profile)
    with torch.no_grad():cost,details=MCVRPPDTW.get_costs(sample_to_batch(sample),torch.tensor([row['actions']],dtype=torch.long),return_details=True)
    costs.append(float(cost.item()));raw.append(float(details['total_cost_raw'].item()))
    Config.set_normalization_profile(50,Config._default_normalization_profile(50))
    with torch.no_grad():legacy,_=MCVRPPDTW.get_costs(sample_to_batch(sample),torch.tensor([row['actions']],dtype=torch.long),return_details=True)
    legacy_costs.append(float(legacy.item()))
   Config.set_normalization_profile(50,canonical_profile)
   expected=json.loads((d/'eval.json').read_text())['aggregate']
   err=abs(sum(costs)/len(costs)-expected['train_cost_mean'])
   rawerr=abs(sum(raw)/len(raw)-expected['total_cost_raw_mean'])
   legacy_error=abs(sum(legacy_costs)/len(legacy_costs)-expected['train_cost_mean'])
   assert len(costs)==2 and legacy_error<.02 and rawerr<.02,(label,legacy_error,rawerr)
   report['model_cost_replay'].append(dict(model=label,samples=2,reported_unit_profile_objective_mean=expected['train_cost_mean'],canonical_objective_mean=sum(costs)/len(costs),canonical_objectives=costs,raw_costs=raw,unit_profile_reproduction_error=legacy_error,canonical_vs_reported_difference=err,raw_cost_mean_error=rawerr));save()
  print('PASS six-model common-action cost replay',flush=True)
  common=dict(num_vehicles=9,eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False),allow_reject=True,fill_missing_orders=False)
  for instance,sample in enumerate(bundle['data']):
   for seed in (1234,4321):
    for method in ('sa_fixed_objective','sa_fixed_pax_lex','ga_objective'):
     label=f'{instance}_{seed}_{method}';trace=OUT/(label+'.jsonl');records=[];start=time.monotonic()
     print('RUN',label,flush=True)
     def record(score,info,proposal):
      a=info['independent_audit']
      row=dict(evaluation=len(records)+1,search_score=score,objective=info['objective_cost'],raw_cost=info['raw_total_cost'],completed=a['completed'],unfulfilled=a['unfulfilled'],audit=a,proposal=proposal,actions=info['action_trace'],fallback_count=info.get('mask_replay_fallback_count'),seconds=time.monotonic()-start)
      with trace.open('a') as stream:stream.write(json.dumps(row)+'\n')
      records.append(row)
      assert math.isfinite(score) and math.isfinite(row['objective']) and a['hard_valid'] and a['unfulfilled']==0, row
      if len(records)%25==0:print('PROGRESS',label,len(records),'/100',round(time.monotonic()-start,1),'s',flush=True)
     if method=='ga_objective':solver=PilotGA(population_size=10,generations=10,mutation_rate=.2,elite_size=2,seed=seed,**common)
     else:solver=PilotSA(iterations=99,initial_temperature=50,cooling_rate=.995,seed=seed,scoring_mode='objective' if method.endswith('_objective') else 'pax_lex',**common)
     solver.recorder=record
     remaining=600-(time.monotonic()-started)
     assert remaining>0
     signal.alarm(max(1,min(90,int(remaining))))
     try:info=solver.solve(sample)
     finally:signal.alarm(0)
     assert len(records)==100
     best=info['independent_audit']
     report['rows'].append(dict(instance=instance,search_seed=seed,method=method,evaluations=len(records),seconds=time.monotonic()-start,objective=info['objective_cost'],raw_cost=info['raw_total_cost'],audit=best,initial_objective=records[0]['objective'],unique_proposals=len({json.dumps(r['proposal']) for r in records}),unique_actions=len({tuple(r['actions']) for r in records}),unique_objectives=len({r['objective'] for r in records}),minimum_candidate_objective=min(r['objective'] for r in records),guard_stats=dict(STATS)))
     save();print('DONE',label,'completed',best['completed'],'objective',round(info['objective_cost'],3),flush=True)
  report['status']='completed'
 except BaseException as exc:
  report['status']='failed';report['error']=repr(exc);raise
 finally:report['elapsed_seconds']=time.monotonic()-started;save()

if __name__=='__main__':main()
