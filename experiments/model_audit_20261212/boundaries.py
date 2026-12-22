"""Propose isolated corrections; leave experimental source SHA and archive untouched."""
from audit_static import *
import difflib
from torch.utils.data import default_collate
sys.path.insert(0,str(exp.parent))
import problem_mcvrptw_v2 as orig
torch.set_num_threads(1)
def patch(path,changes):
 old=path.read_text();new=old
 for a,b in changes:
  assert a in new,a;new=new.replace(a,b)
 name=str(path.relative_to(exp.parent))
 patchfile.writelines(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'a/'+name,'b/'+name))
 return new
patchfile=open('review.patch','w')
p=exp.parent/'problem_mcvrptw_v2.py'
code=patch(p,[
 ('        passenger_total_ride_time_violations = torch.zeros', '        ride_any = torch.zeros(batch_size, device=device)\n        passenger_total_ride_time_violations = torch.zeros'),
 ('                passenger_total_ride_time_violations = passenger_total_ride_time_violations + (',"""                ride_any += (valid_passenger_delivery & (
                    (ride_time_minutes > Config.PASSENGER_MAX_RIDE_TIME_MINUTES + 0.006)
                    | (excess_ride_time_minutes > Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES + 0.006)
                )).float()
                passenger_total_ride_time_violations = passenger_total_ride_time_violations + ("""),
 ("'passenger_ride_time_violations': passenger_total_ride_time_violations","'passenger_ride_time_violations': ride_any"),('5. 早到等待，不罚成本；当前不显式建模 depot 端延迟出发决策','5. 首站按起窗倒推离场，早到等待。'),('current_time = torch.where(leaving_depot, dispatch_time, current_time)','current_time = torch.where(leaving_depot, dispatch_time + depart_travel, current_time)\n                    arrival_times[:, t] = current_time'),('ride_time_minutes = torch.clamp((arrival_times[:, t] - delivery_pickup_finish)','ride_time_minutes = torch.clamp((start_service - delivery_pickup_finish)'),('delay > 1e-5','delay > 1e-4'),('delay <= 1e-5','delay <= 1e-4'),('RIDE_TIME_MINUTES + 1e-5','RIDE_TIME_MINUTES + 0.006')])
statecode=patch(exp.parent/'state_mcvrptw_v2.py',[
 ("ride_time = arrival_time - pickup_time","ride_time = max(arrival_time, float(delivery_earliest[order_idx].item())) - pickup_time"),
 ("latest_arrival >= 0.0 and arrival_time > latest_arrival", "latest_arrival >= 0.0 and max(arrival_time, delivery_earliest_value) > latest_arrival"),
 ("latest_arrival = float(cached_problem['latest_arrival'][order_pos])","latest_arrival = float(cached_problem['latest_arrival'][order_pos])\n            delivery_earliest_value = float(cached_problem['delivery_earliest'][order_pos])"),
 ('delivery_arrival = arrival_time.gather(1, delivery_indices.unsqueeze(0).expand(batch_size, -1))','delivery_arrival = torch.maximum(\n                arrival_time.gather(1, delivery_indices.unsqueeze(0).expand(batch_size, -1)),\n                time_windows_active[:, n_orders + 1:2 * n_orders + 1, 0],\n            )')])
timecode='''    close = (engine.c["OPERATION_END"] - engine.c["OPERATION_START"]) * 60
    closed_ids = {e["node"] - engine.n for e in log
                  if e["event"] == "service" and e["node"] > engine.n
                  and e["finish"] <= close + 1e-7}
    return dict(
        label=label, cap=cap, minimum=minimum, budget_seconds=budget,
        completed=completed, closed_completed=len(closed_ids),
        dynamic_completed=sum(releases[i] > 0 for i in closed_ids),'''
dynamic=patch(src/'run_dynamic_budget_threshold.py',[('''    return dict(
        label=label, cap=cap, minimum=minimum, budget_seconds=budget,
        completed=completed,
        dynamic_completed=sum(releases[i] > 0 for i in audit["delivered"]),''',timecode)])
patchfile.close()
ns={'__file__':str(p),'__name__':'test_variant'}
exec(compile(code,str(p),'exec'),ns)
cfg=read(exp/'action_ranking_20261202/formal/protocol.json')['profile']
for conf in (orig.Config,ns['Config']):conf.set_normalization_profile(50,cfg)
def compare(samples):
 d=default_collate([{k:x[k] for k in ['loc','depot','node_type','time_windows','demand_passenger','demand_cargo','road_distance_matrix_km','road_travel_time_matrix_hours'] if k in x} for x,rr in samples])
 T=torch.nn.utils.rnn.pad_sequence([torch.tensor(sum([r+[0] for r in rs],[])+[101]*(50-sum(len(r)//2 for r in rs))) for x,rs in samples],batch_first=True)
 return [m.get_costs(d,T,True)[1] for m in (orig.MCVRPPDTW,ns['MCVRPPDTW'])]
S=load(exp/'action_ranking_20261202/formal/cases.pt')
R=load(exp/'p0_20261207/road.pt')
for kind,items in [('synthetic',[(S[x['scene']],x[s+'_routes']) for x in read(next(exp.parent.glob('deliverables/学位*/第三章复核/共同场景结果.json')))['rows'] for s in ['initial','final']]),('road',[(R[i],x[s]['routes']) for i in range(1,33) for x in read(exp/f'p0_20261207/road_results/scene_{i:03}.json').values() for s in ['initial','final']])]:
 before,after=compare(items)
 print(kind,'count',len(items))
 for key in ['objective_total','passenger_pickup_hard_violations','passenger_ride_time_minutes_total','passenger_ride_time_violations']:
  diff=(after[key]-before[key]).abs()
  print(key,before[key].sum().item(),after[key].sum().item(),'changed >.001',sum(diff>.001).item(),'max',max(diff).item())
 for idx in torch.nonzero(before['passenger_pickup_hard_violations']).flatten().tolist():
  x,rs=items[idx];a=arrays(x);y,z,*_=replay(a,rs)
  print('flagged',idx,max((value[0]-a[2][v,1],v) for v,value in z.items()))
# Corner case: first leg 12 min, first pickup window opens at zero. Delivery must wait until minute 52.
s={k:v.clone() for k,v in S[0].items() if torch.is_tensor(v)}
s['depot'][:]=0;s['loc'][:]=.0;s['loc'][:,0]=.5
s['node_type'][:]=1;s['demand_passenger'][:50]=1/15;s['demand_passenger'][50:]=-1/15;s['demand_cargo'][:]=0
s['time_windows'][:]=torch.tensor([10.,16.]);s['time_windows'][50,0]=10+52/60
s['time_windows'][1,1]=10+10/60
before,after=compare([(s,[[1,2,52,51,3,53,4,54]])])
for key in ['passenger_pickup_hard_violations','passenger_ride_time_minutes_max','passenger_ride_time_violations']:
 print('edge',key,before[key].item(),after[key].item())
assert abs(after['passenger_ride_time_minutes_max'].item()-37)<.001 and after['passenger_ride_time_violations'].item()==1 and after['passenger_pickup_hard_violations'].item()==1
# Validate revised dynamic counter by injecting an end-of-day service record with delivery starting on time but finishing late.
from types import SimpleNamespace
env=dict(engine=SimpleNamespace(c={'OPERATION_START':10,'OPERATION_END':16},n=50),log=[dict(node=51,event='service',finish=360),dict(node=52,event='service',finish=361)],releases={1:1,2:2})
exec('\n'.join(t[4:] for t in timecode.split('    return dict(')[0].splitlines()),env);assert env['closed_ids']=={1}
print('late delivery tested',env['closed_ids'])

s['time_windows'][50,0]=10+95/60
after=compare([(s,[[1,2,52,51,3,53,4,54]])])[1]
for k in ('passenger_ride_time_violations','passenger_total_ride_time_violations','passenger_excess_ride_time_violations'):assert after[k].item()==1
print('double violations counted once')

sys.path.insert(0,str(src))
state_ns={'__name__':'state_check'};exec(compile(statecode,'state_mcvrptw_v2.py','exec'),state_ns)
State=state_ns['StateMCVRPPDTW']
from types import SimpleNamespace
q=SimpleNamespace(SERVICE_TIME=.05,MAX_TRIP_TIME=3.,OPERATION_END=16.)
cache=dict(passenger_flags=[True],pickup_times=[10.],latest_arrival=[10.5],delivery_earliest=[10.6],travel_rows=[[0.2]],delivery_to_depot_time=[0.1])
assert not State._cached_completion_problem_step_feasible(q,10.,10.,0,0,cache)[0]
cache['delivery_earliest']=[10.5]
assert State._cached_completion_problem_step_feasible(q,10.,10.,0,0,cache)[0]
from run_dynamic_stochastic_epoch import C,PROFILE,ThresholdEngine
from audit_dynamic import flow
dyn={'__name__':'check_runner','__file__':str(src/'run_dynamic_budget_threshold.py')}
exec(compile(dynamic,dyn['__file__'],'exec'),dyn)
s=load(src/'dynamic_equal_epoch_budget_20261127/cases.pt')[0]
rel,dead=flow(arrays(s),27112732)
record=dyn['run_case'](s,ThresholdEngine(s,C,PROFILE,4,vehicles=9),5,4,rel,dead,'D0',None)
assert record['closed_completed']==record['completed']
print('cached state boundary + dynamic patched run OK',record['closed_completed'])
