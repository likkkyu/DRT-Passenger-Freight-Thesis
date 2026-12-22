"""CPU audit of saved node routes; reconstruction assumptions are explicit."""
from pathlib import Path
import sys,json,math,statistics,time
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'experiments/reject_ablation_20261029'))
import torch
torch.set_num_threads(1)
from problem_mcvrptw_v2 import Config,MCVRPPDTWDataset
from route_audit import audit
out=Path(__file__).parent;reports=[]
for name in ['ga_results_50_aligned_strict_500.json','sa_results_50_aligned_strict_500.json','ga_results_100_aligned_strict_500.json','sa_results_200_aligned_strict_500.json']:
 d=json.loads((ROOT/'outputs_cmp'/name).read_text());n=d['graph_size'];samples=MCVRPPDTWDataset(num_samples=d['num_samples'],graph_size=n,seed=99999).data
 rows=[];dist_errors=[]
 for saved in d['results']:
  sample=samples[int(saved['instance_id'])];coords=[sample['depot'].tolist()]+sample['loc'].tolist();distance=0.;actions=[0]
  for route in saved['routes']:
   nodes=[0,*route,0];distance+=sum(math.dist(coords[a],coords[b])*Config.AREA_SIZE for a,b in zip(nodes,nodes[1:]));actions.extend(route);actions.append(0)
  dist_errors.append(abs(distance-saved['total_distance']))
  actions += [2*n+1]*int(round(saved['rejected_orders']))
  kw=saved.get('state_kwargs') or d.get('state_kwargs')
  cfg=dict(start=Config.OPERATION_START,end=Config.OPERATION_END,area=Config.AREA_SIZE,speed=Config.VEHICLE_SPEED,trip=Config.MAX_TRIP_TIME,service=Config.SERVICE_TIME,min_dispatch=kw['min_orders_per_dispatch'],hard_cargo=Config.HARD_CARGO_PICKUP_TIMEWINDOW,ride=Config.PASSENGER_MAX_RIDE_TIME_MINUTES/60,excess=Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES/60,max_open=kw['max_concurrent_open_orders'],vehicles=Config.get_default_num_vehicles(n))
  a=audit(sample,actions,cfg);a['instance_id']=saved['instance_id'];a['saved_unfulfilled']=saved['unfulfilled_orders'];rows.append(a)
 report={'file':name,'samples':len(rows),'assumed_seed':99999,'max_distance_reconstruction_error_km':max(dist_errors),'distance_alignment_within_0_001km':all(x<=.001 for x in dist_errors),'hard_valid_reconstructed':sum(not any(v['kind']!='min_dispatch' for v in x['violations']) for x in rows),'reconstructed_unfulfilled_total':sum(x['unfulfilled'] for x in rows),'saved_unfulfilled_total':sum(x['saved_unfulfilled'] for x in rows),'rows':rows,'limitations':['sample regenerated, original raw sample hashes absent','synthetic rejection actions moved to end; original rejected identities unavailable','depot endpoints inferred from stored route lists; original full action trace absent','not a certificate of original full decoder trace']}
 (out/(name.replace('.json','_reconstruction_audit.json'))).write_text(json.dumps(report,indent=2));reports.append({k:v for k,v in report.items() if k!='rows'});print(reports[-1],flush=True)
(out/'reconstruction_summary.json').write_text(json.dumps(reports,indent=2))
