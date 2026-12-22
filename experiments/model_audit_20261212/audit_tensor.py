from audit_static import *
sys.path.insert(0,str(exp.parent))
from problem_mcvrptw_v2 import MCVRPPDTW,Config
from torch.utils.data import default_collate
torch.set_num_threads(1)
root=exp/'action_ranking_20261202/formal'
plan=read(root/'protocol.json')
print('config diff',[(k,getattr(Config,k,None),v) for k,v in plan['config'].items() if getattr(Config,k,None)!=v])
print('default norm',Config.get_normalization_profile(50))
Config.set_normalization_profile(50,plan['profile'])
def compare(items):
 fields='loc depot demand_passenger demand_cargo time_windows node_type road_distance_matrix_km road_travel_time_matrix_hours'.split()
 D=default_collate([{k:z[k] for k in fields if k in z} for z,rs,c in items])
 T=torch.nn.utils.rnn.pad_sequence([torch.tensor(sum([list(r)+[0] for r in rs],[])+[101]*(50-c['completed'])) for z,rs,c in items],batch_first=True)
 _,mat=MCVRPPDTW.get_costs(D,T,True)
 for a,b in [('objective','objective_total'),('distance','total_distance'),('completed','completed_orders'),('vehicles','used_vehicles'),('passenger_delay_cost','passenger_delivery_delay_cost_raw'),('cargo_delay_cost','cargo_delay_cost_raw'),('energy','energy_cost_raw')]:
  delta=np.abs(mat[b].numpy()-[c[a] for z,rs,c in items]);print(a,'max',delta.max(),'>1e-3',sum(delta>.001),'>1e-2',sum(delta>.01))
  assert not delta.any() if a in ('completed','vehicles') else np.isfinite(delta).all()
 for k in ['trip_overtime_hours','passenger_pickup_hard_violations','passenger_ride_time_violations','unfulfilled_orders','forced_underfilled_dispatch_declines']: print(k,mat[k].sum().item())
z=load(root/'cases.pt')
compare([(z[x['scene']],x[s+'_routes'],x[s]) for x in read(next(exp.parent.glob('deliverables/学位*/第三章复核/共同场景结果.json')))['rows'] for s in ['initial','final']])
z=load(exp/'p0_20261207/road.pt')
compare([(z[i],x[s]['routes'],x[s]['cost']) for i in range(1,33) for x in read(exp/f'p0_20261207/road_results/scene_{i:03}.json').values() for s in ['initial','final']])
z=load(road);m=[];cnt=Counter()
for i,d in enumerate(z):
 a=arrays(d)
 for path in road.parent.glob(f'road_native_formal_test_v1_*/instance_{i:03}.json'):
  rec=read(path)
  for arm in ('insertion','neural','lns','neural_lns'):
   if arm in rec:
    b=rec[arm];assert b['audit']['valid'];cnt[arm]+=1
    m.append([i,arm,b['cost']['completed']])
    if 'routes' in b:check(replay(a,b['routes'])[0],b['cost']);cnt['routes']+=1
  if 'scip' in rec:
   check(replay(a,rec['scip']['routes'])[0],rec['road_engine_cost']);cnt[rec['scip']['status']]+=1
print(cnt,pd.DataFrame(m).groupby(1)[2].mean()*2)
