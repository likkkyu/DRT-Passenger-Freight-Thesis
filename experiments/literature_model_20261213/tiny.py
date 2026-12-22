"""Chapter 3 unit example. Exhaustive verifier, no policy search or calibrated input."""
from dataclasses import replace
from types import SimpleNamespace
from itertools import permutations
from pathlib import Path
import sys,hashlib
g=Path(__file__).resolve().parent
r=g.parents[1]/'thesis_research_20261107'
sys.path.insert(0,str(r))
from dynamic_suffix import VehicleState,OnboardOrder,SuffixPlan,replay_suffix,InfeasibleSuffix,depot_available_time
from dynamic_travel import TravelMinutes
for name in ('dynamic_suffix.py','dynamic_travel.py'):print(name,hashlib.sha256((r/name).read_bytes()).hexdigest())
P=[1/15,0,1/15,0];F=[0,1/20,0,1/20]
e=SimpleNamespace(n=4,c=dict(OPERATION_START=10,OPERATION_END=16,SERVICE_TIME=.05,HARD_CARGO_PICKUP_TIMEWINDOW=True,PASSENGER_MAX_RIDE_TIME_MINUTES=70,PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=30,MAX_TRIP_TIME=3),
 s=dict(demand_passenger=P+[-x for x in P],demand_cargo=F+[-x for x in F],time_windows=[[10,16]]*8,node_type=[1,0,1,0]*2),
 distance=[[0 if i==j else 4*25/60 for j in range(9)] for i in range(9)])
m=[[0 if i==j else 4 for j in range(9)] for i in range(9)]
e=TravelMinutes.build(4,m,direct=m).bind(e)
initial=VehicleState(0,0,0,0,required=(1,2,3,4))
after=replace(initial,node=1,ready_time=7,passenger_load=1/15,onboard=(OnboardOrder(1,7),))
active=replace(after,ready_time=9)
def check(q,state,lock):
 try:
  ans=replay_suffix(e,state,SuffixPlan(5,11,q) if lock else SuffixPlan(None,None,q))
 except InfeasibleSuffix:return False
 assert ans.returned==60 and ans.completed==(1,2,3,4)
 return True
for prefix,state in [((),initial),((1,),after),((1,5),active)]:
 n=ordered=ok=promise=0
 for q in permutations(sorted(set(range(1,9))-set(prefix))):
  a=prefix+q;n+=1
  pd=all(a.index(v)<a.index(v+4) for v in range(1,5));ordered+=pd
  valid=pd and all(4+7*(a.index(v+4)-a.index(v)-1)<=34 for v in [1,3])
  assert check(q,state,len(prefix)==2)==valid,(prefix,q)
  ok+=valid
  promise+=valid and 4+7*a.index(3)<=32+5
 print(prefix,n,ordered,ok,promise)
 if not prefix:assert ok==1992
c=replay_suffix(e,active,SuffixPlan(5,11,(2,6,3,7,4,8)))
assert c.starts==(11,18,25,32,39,46,53) and depot_available_time(c.returned,5)==65
for q in [(2,6,3,7),(1,2,6,3,7,4,8),(6,2,3,7,4,8)]:
 try:replay_suffix(e,active,SuffixPlan(5,11,q))
 except InfeasibleSuffix as ex:print(q,str(ex))
 else:raise AssertionError
# Completion and 4-order quota must not hide a missing original promise.
assert not check((2,6,4,8),active,True)
print('OK')
