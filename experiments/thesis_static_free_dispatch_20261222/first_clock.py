"""Exercise the actual root get_costs with a diagnostic synthetic route. No file patched."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'thesis_static_score_replay_20261222'))
from probe import cases,verify_inputs,sources,table,trips,check,Instance,sha,HASH
import torch,math
def check_archives(out):
    logs=[]
    for stage in ['formal','dev']:
        totals={}
        for n,i,x,arms in cases(stage):
            ins=Instance(x,n)
            a=totals.setdefault(n,dict(stage=stage,n=n,scenes=0,runs=0,pickups=0,early=0,trips=0,affected=0,min_slack=1e9))
            a['runs']+=len(arms)
            a['scenes']+=1
            slack={k:60*(x['time_windows'][k-1][0]-10)-2.4*ins.d(0,k) for k in range(1,n+1)}
            a['pickups']+=n
            a['early']+=sum(u< -1.e-5 for u in slack.values())
            a['min_slack']=min(a['min_slack'],min(slack.values()))
            for v in arms.values():
                for p in trips(n,v['actions']):
                    a['trips']+=1
                    a['affected']+=slack[p[0]]< -1.e-5
        logs.extend(totals.values())
    table(out/'scope.csv',logs)
    print(sum(a['runs'] for a in logs),sum(a['affected'] for a in logs),flush=True)
def toy(out,profile):
    _,m=sources()
    n=100
    m.Config.set_normalization_profile(n,profile)
    logs=[]
    for network in ['euclid','matrix']:
        for release in [0,6,12,18]:
            # Four unit parcels. All pickup and delivery points at the same 5 km station.
            loc=torch.tensor([[[.5,0.]]*(2*n)])
            b=dict(depot=torch.zeros(1,2),loc=loc,demand_passenger=torch.zeros(1,2*n),
                demand_cargo=torch.tensor([[.05]*n+[-.05]*n]),node_type=torch.zeros(1,2*n),
                time_windows=torch.tensor([[[10.+release/60,11.]]*n+[[10.,10.+29.5/60]]*n]))
            if network=='matrix':
                km=torch.zeros(1,201,201)
                km[:,0,1:]=5;km[:,1:,0]=5
                b.update(road_distance_matrix_km=km,road_travel_time_matrix_hours=km/25)
            act=torch.tensor([[1,2,3,4,101,102,103,104,0]+[201]*96])
            with torch.inference_mode():
                J,d=m.MCVRPPDTW.get_costs(b,act,return_details=True)
            def late(t):return sum(max(t+3*k-29.5,0) for k in [4,5,6,7])
            check(d['completed_orders'].item()==4 and d['used_vehicles'].item()==1 and abs(d['total_distance'].item()-10)<1e-6,'synthetic')
            obs=d['cargo_delay_minutes'].item()
            phys=late(max(release,12))
            check(abs(obs-late(release))<.001,'unexpected behavior')
            logs.append(dict(network=network,release_min=release,earliest_service_min=max(12,release),
                physical_late_min=phys,root_late_min=obs,under_min=phys-obs,J=J.item(),hash=HASH[1]))
            print(network,release,phys,obs,flush=True)
    table(out/'synthetic.csv',logs)
if __name__=='__main__':
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    out=HERE/sys.argv[1]
    check(out.parent==HERE and not out.exists(),'fresh')
    out.mkdir()
    profile=verify_inputs()[100]
    toy(out,profile)
    check_archives(out)
