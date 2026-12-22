"""Exact node-level service trace for paired DRL and SCIP incumbents."""
from common import *
from scip_selective import arc_matrices,lists
import argparse,csv,json,math

def clock(hour):
 total=round(hour*3600);h=(total//3600)%24;m=(total%3600)//60;s=total%60
 return f'{h:02d}:{m:02d}:{s:02d}'

def split(actions,n):
 routes=[];cur=[]
 for x in actions:
  if x==0:
   if cur:routes.append(cur);cur=[]
  elif x<=2*n:cur.append(x)
 if cur:raise ValueError('Unclosed route')
 return routes

def trace(sample,actions,method,c,p):
 s=lists(sample);n=len(s['loc'])//2;d,tr,semantics=arc_matrices(s,c);routes=split(actions,n);rows=[];summaries=[]
 total_energy=total_distance=passenger_delay_minutes=cargo_delay_minutes=0.;accepted=set()
 for rid,route in enumerate(routes,1):
  cur=0;first=route[0];departure=max(c['OPERATION_START'],s['time_windows'][first-1][0]-tr[0,first]);now=departure;lp=lc=0.;active={};cum_pp=cum_pd=cum_cp=cum_cd=completed=0;route_energy=route_distance=0.;route_rows=[]
  for seq,node in enumerate(route,1):
   j=node-1;oid=j%n+1;pickup=node<=n;kind='passenger' if s['node_type'][j]==1 else 'cargo';km=d[cur,node];travel=tr[cur,node]
   arc_energy=km*c['ENERGY_BASE']*(1+(lp*c['PASSENGER_CAPACITY']*c['PASSENGER_WEIGHT_KG']+lc*c['CARGO_CAPACITY']*c['CARGO_UNIT_WEIGHT_KG'])/c['ENERGY_WEIGHT_REF'])*c['ELECTRICITY_PRICE']
   arrival=now+travel;earliest,latest=s['time_windows'][j];service=max(arrival,earliest);finish=service+c['SERVICE_TIME'];waiting=max(0.,service-arrival)*60;arrival_late=max(0.,arrival-latest)*60;service_late=max(0.,service-latest)*60;charged=arrival_late if not pickup else 0.
   ride=direct=excess=None
   if pickup:
    active[oid]=(kind,finish);accepted.add(oid)
    if kind=='passenger':cum_pp+=1
    else:cum_cp+=1
   else:
    opened_kind,pickup_finish=active.pop(oid)
    if kind=='passenger':
     cum_pd+=1;ride=(service-pickup_finish)*60;direct=tr[oid,oid+n]*60;excess=ride-direct;passenger_delay_minutes+=charged
    else:cum_cd+=1;cargo_delay_minutes+=charged
    completed+=1
   lp+=s['demand_passenger'][j];lc+=s['demand_cargo'][j]
   active_passenger=sum(v[0]=='passenger' for v in active.values());active_cargo=sum(v[0]=='cargo' for v in active.values())
   row=dict(method=method,route=rid,sequence=seq,node_id=node,order_id=oid,event='pickup' if pickup else 'delivery',order_type=kind,depart_from_previous=clock(now),travel_minutes=travel*60,arrival=clock(arrival),time_window_start=clock(earliest),time_window_end=clock(latest),service_start=clock(service),service_finish=clock(finish),waiting_minutes=waiting,arrival_lateness_minutes=arrival_late,service_start_lateness_minutes=service_late,charged_delivery_delay_minutes=charged,passenger_ride_minutes=ride,passenger_direct_minutes=direct,passenger_excess_minutes=excess,active_passenger_orders_after=active_passenger,active_cargo_orders_after=active_cargo,normalized_passenger_load_after=lp,normalized_cargo_load_after=lc,cumulative_passenger_pickups=cum_pp,cumulative_passenger_deliveries=cum_pd,cumulative_cargo_pickups=cum_cp,cumulative_cargo_deliveries=cum_cd,completed_orders_this_route=completed,arc_distance_km=km,arc_energy_cost=arc_energy)
   rows.append(row);route_rows.append(row);route_energy+=arc_energy;route_distance+=km;cur=node;now=finish
  km=d[cur,0];travel=tr[cur,0];arc_energy=km*c['ENERGY_BASE']*(1+(lp*c['PASSENGER_CAPACITY']*c['PASSENGER_WEIGHT_KG']+lc*c['CARGO_CAPACITY']*c['CARGO_UNIT_WEIGHT_KG'])/c['ENERGY_WEIGHT_REF'])*c['ELECTRICITY_PRICE'];returned=now+travel;route_energy+=arc_energy;route_distance+=km
  summaries.append(dict(method=method,route=rid,departure=clock(departure),return_arrival=clock(returned),trip_minutes=(returned-departure)*60,completed_orders=completed,passenger_orders=sum(r['event']=='delivery' and r['order_type']=='passenger' for r in route_rows),cargo_orders=sum(r['event']=='delivery' and r['order_type']=='cargo' for r in route_rows),nodes=len(route),distance_km=route_distance,energy_cost=route_energy,charged_delay_minutes=sum(r['charged_delivery_delay_minutes'] for r in route_rows),max_arrival_lateness_minutes=max((r['arrival_lateness_minutes'] for r in route_rows),default=0.)))
  total_energy+=route_energy;total_distance+=route_distance
 rejected=sorted(set(range(1,n+1))-accepted);b1=c['CARGO_DELAY_TIER1_MIN'];b2=c['CARGO_DELAY_TIER2_MIN'];cargo_cost=min(cargo_delay_minutes,b1)*c['CARGO_DELAY_COST']+max(0.,min(cargo_delay_minutes,b2)-b1)*c['CARGO_DELAY_COST_30_60']+max(0.,cargo_delay_minutes-b2)*c['CARGO_DELAY_COST_60_PLUS']
 return dict(rows=rows,routes=summaries,rejected_order_ids=rejected,reconstructed=dict(energy=total_energy,distance=total_distance,passenger_delay_minutes=passenger_delay_minutes,passenger_delay_cost=passenger_delay_minutes*c['PASSENGER_DELAY_COST'],cargo_delay_minutes=cargo_delay_minutes,cargo_delay_cost=cargo_cost,vehicle_cost=len(routes)*c['VEHICLE_COST'],reject_penalty=len(rejected)*c['ALPHA_REJECT']),distance_semantics=semantics)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--formal-root',required=True);ap.add_argument('--instance',type=int,default=0);ap.add_argument('--output',required=True);a=ap.parse_args();root=Path(a.formal_root);out=Path(a.output);out.mkdir(parents=True,exist_ok=False);plan=json.loads((root/'plan.json').read_text());scenario=Path(plan['scenarios']['100']['path']);bundle=torch.load(scenario,map_location='cpu',weights_only=False);c,p=configure(100,bundle);install_deployment_patches();sample=bundle['data'][a.instance]
 drl=None;drl_source=None
 for path in sorted((root/'results').glob('drl_n100_*/report.json')):
  rep=json.loads(path.read_text())
  for row in rep['rows']:
   if row['instance']==a.instance:drl=row;drl_source=path
 if drl is None:raise RuntimeError('DRL instance not found')
 spath=root/'results'/f'scip_n100_{a.instance:02d}'/'report.json';srep=json.loads(spath.read_text());srow=srep['rows'][0]
 if srow['instance']!=a.instance:raise RuntimeError('SCIP instance mismatch')
 verified_drl=verify_actions(sample,drl['actions'],100,c,p);verified_scip=verify_actions(sample,srow['result']['actions'],100,c,p)
 traces={'DRL':trace(sample,drl['actions'],'DRL',c,p),'SCIP':trace(sample,srow['result']['actions'],'SCIP',c,p)}
 for method,t in traces.items():
  expected=verified_drl['cost'] if method=='DRL' else verified_scip['cost'];r=t['reconstructed'];errs=dict(energy=abs(r['energy']-expected['energy']),distance=abs(r['distance']-expected['distance']),passenger_delay_cost=abs(r['passenger_delay_cost']-expected['passenger_delay_cost']),cargo_delay_cost=abs(r['cargo_delay_cost']-expected['cargo_delay_cost']),vehicle_cost=abs(r['vehicle_cost']-expected['vehicle_cost']),reject_penalty=abs(r['reject_penalty']-expected['reject_penalty']))
  if max(errs.values())>.02:raise RuntimeError((method,'trace reconstruction mismatch',errs))
  t['reconstruction_errors']=errs
 fields=list(traces['DRL']['rows'][0]);
 with (out/'all_node_events.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(traces['DRL']['rows']+traces['SCIP']['rows'])
 fields=list(traces['DRL']['routes'][0]);
 with (out/'route_summary.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(traces['DRL']['routes']+traces['SCIP']['routes'])
 evidence=dict(status='passed',scope='paired N100 node-level trace on one frozen formal instance; descriptive case, not independent statistical replication',instance=a.instance,scenario=str(scenario),scenario_sha256=sha256(scenario),drl_report=str(drl_source),scip_report=str(spath),drl_verified=verified_drl,scip_verified=verified_scip,scip_solver={k:srow['result'].get(k) for k in ['status','objective','primal_bound','dual_bound','gap','relative_gap_to_primal','nodes','build_seconds','solve_seconds','variables','constraints','warm_start_added','feasibility_tolerance']},traces=traces)
 (out/'trace_evidence.json').write_text(json.dumps(evidence,indent=2))
 print('PASS instance',a.instance,'DRL routes',len(traces['DRL']['routes']),'SCIP routes',len(traces['SCIP']['routes']),'node events',len(traces['DRL']['rows'])+len(traces['SCIP']['rows']),flush=True)
if __name__=='__main__':main()
