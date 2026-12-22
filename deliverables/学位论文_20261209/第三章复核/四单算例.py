"""Deterministic four-request witness and exact enumeration. Time input in hours."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
import json
import sys
root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / "experiments/shenzhen_real_road_20261112"),str(root/"thesis_research_20261107")]
from road_route_engine import RoadRouteEngine
from dynamic_suffix import depot_available_time
p = json.loads((root/"experiments/action_ranking_20261202/formal/protocol.json").read_text())
matrix = [[0 if i==j else 4/60 for j in range(9)] for i in range(9)]
sample = dict(loc=[[0,0]]*8, road_travel_time_matrix_hours=matrix,
    road_distance_matrix_km=[[25*t for t in row] for row in matrix],
    time_windows=[[10,16] for i in range(8)],node_type=[1,0,1,0]*2,
    demand_passenger=[1/15,0,1/15,0,-1/15,0,-1/15,0],
    demand_cargo=[0,1/20,0,1/20,0,-1/20,0,-1/20])
def engine(s):
    return RoadRouteEngine(s,p["config"],p["profile"],vehicles=1)
base=engine(sample)
route=(1,5,2,6,3,7,4,8)
assert base.cost([route])["completed"]==4
assert base.route((5,1,*route[2:])) is None
assert base.route(route[:-1]) is None
assert base.route(route[:-2]) is not None and base.cost([route[:-2]]) is None
for field,pos in [("demand_passenger",0),("demand_cargo",1)]:
    modified=deepcopy(sample)
    modified[field][pos],modified[field][pos+4]=1.01,-1.01
    assert engine(modified).route(route) is None
def change_window(idx, pair):
    modified=deepcopy(sample)
    modified["time_windows"][idx]=pair
    return engine(modified)
assert change_window(0,[10,10.05]).route(route) is None
assert change_window(4,[10,10.1]).route(route)["passenger_minutes"]>4.99
assert change_window(4,[10.8,16]).route(route) is None # excess ride time
assert change_window(4,[11.5,16]).route(route) is None # both ride limits
def return_check(minutes):
    modified=deepcopy(sample)
    modified["road_travel_time_matrix_hours"][8][0]=minutes/60
    modified["road_distance_matrix_km"][8][0]=25*minutes/60
    return engine(modified).cost([route])
assert return_check(124) and return_check(125) is None # 56 + final leg
assert change_window(0,[15.25,16]).route(route) is None # over closing time
assert depot_available_time(660,5)==665
count=sum(base.cost([seq]) is not None for seq in permutations(range(1,9)))
# On this uniform-time instance, the only nontrivial checks after pairing
# are the two passenger excess-ride bounds. Each intervening stop adds 7 min.
def independent_feasible(seq):
    if any(seq.index(i) >= seq.index(i+4) for i in range(1,5)):
        return False
    return all(7*(seq.index(i+4)-seq.index(i)-1) <= 30 for i in (1,3))
for seq in permutations(range(1,9)):
    assert independent_feasible(seq) == (base.cost([seq]) is not None)
print(json.dumps(dict(permutations=40320,feasible=count,depart="10:00",return_time="11:00",
    next_available="11:05",route=route,cost=base.cost([route])),ensure_ascii=False,indent=2))
