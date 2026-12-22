from pathlib import Path
import sys,json,itertools,collections
src=Path(__file__).resolve().parents[2]/'thesis_research_20261107'
sys.path.insert(0,str(src))
from paired_fleet_study import C,PROFILE
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints
from dynamic_suffix import *
samples,_=fingerprints(src/'dynamic_local_exact_coverage_v1/cases.pt')
for ix,w in enumerate(json.loads((src/'dynamic_local_exact_primary_20261204.json').read_text())['primary_only']['witnesses']):
 s=w['state'];e=ThresholdEngine(samples[w['instance']],C,PROFILE,4,vehicles=9)
 state=VehicleState(w['vehicle'],s['node'],s['ready_time'],s['trip_departure'],s['passenger_load'],s['cargo_load'],tuple(OnboardOrder(**a) for a in s['onboard']),tuple(s['completed']),tuple(s['required']))
 a=tuple(s['primary_flexible']);plan=SuffixPlan(None,None,a);x=w['new_order']
 assert not insertion_options(e,state,plan,x)
 opts=relocate_one_pair_options(e,state,plan,x)
 assert tuple(w['suffix']) in [v[2] for v in opts]
 if ix not in (0,7):continue
 reasons=collections.Counter()
 for j,k in itertools.combinations(range(len(a)+2),2):
  t=list(a);t.insert(j,x);t.insert(k,x+50)
  try:replay_suffix(e,state,SuffixPlan(None,None,tuple(t)),4)
  except InfeasibleSuffix as err:reasons[str(err)]+=1
 print(ix,w['time'],state,reasons,len(opts))
 for seq in [a,tuple(w['suffix'])]:
  c=replay_suffix(e,state,SuffixPlan(None,None,seq),4)
  lp=state.passenger_load*15;lf=state.cargo_load*20
  print('return',c.returned)
  for node,arr,st in zip(seq,c.arrivals,c.starts):
   lp+=e.s['demand_passenger'][node-1]*15;lf+=e.s['demand_cargo'][node-1]*20
   print(node,e.s['node_type'][node-1],round(arr,2),round(st,2),round(lp),round(lf),round((e.s['time_windows'][node-1][1]-10)*60,2))
