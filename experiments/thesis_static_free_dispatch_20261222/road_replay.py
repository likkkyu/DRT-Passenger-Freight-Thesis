"""Root module vs. independent physical replay, with intermediate clock to isolate each convention."""
from road_clock import *
from probe import rows
def batch(m,buf,logs):
    actions=[sum((r+[0] for r in routes),[])+[101]*(50-cost['completed']) for _,x,routes,cost in buf]
    length=max(map(len,actions))
    pi=torch.tensor([a+[0]*(length-len(a)) for a in actions])
    x={k:torch.stack([v[k] for _,v,_,_ in buf]).float() for k in buf[0][1]}
    with torch.inference_mode():
        _,d=m.MCVRPPDTW.get_costs(x,pi,return_details=True)
    for j,(a,v,routes,cost) in enumerate(buf):
        val=lambda k:d[k][j].item()
        check(abs(val('total_distance')-cost['distance'])<.005 and val('completed_orders')==cost['completed'],'routes')
        a.update(root_passenger=val('passenger_ride_time_minutes_total'),root_count_excess=val('passenger_excess_ride_time_violations'),
            root_count_long=val('passenger_total_ride_time_violations'),root_cargo=val('cargo_delay_minutes'),root_charge=val('cargo_delay_cost_raw'),
            stored_charge=cost['cargo_delay_cost'])
        check(abs(a['root_passenger']-a['estimate'])<.03,'ride',j,a)
        check(abs(a['root_cargo']-a['cargo'])<.03,'cargo',j,a)
        logs.append(a)
def main(out):
    torch.set_num_threads(1)
    profile=verify_inputs()[50]
    _,m=sources()
    m.Config.set_normalization_profile(50,profile)
    buf=[];logs=[]
    for src,i,seed,arm,x,routes,cost,h in scenarios():
        v={k:x[k] for k in ['loc','depot','time_windows','node_type','demand_passenger','demand_cargo']}
        v['road_distance_matrix_km']=x[('straight' if arm=='straight_fixed25' else 'road')+'_distance_matrix_km']
        v['road_travel_time_matrix_hours']=(v['road_distance_matrix_km']/25 if arm.endswith('fixed25') else x['road_travel_time_matrix_hours'])
        mat=v['road_travel_time_matrix_hours'].tolist()
        tw=v['time_windows'].tolist()
        typ=v['node_type'].tolist()
        def rides(root,service):
            times={};count=0;late=0.
            for path in routes:
                ends={}
                t=max(10,tw[path[0]-1][0]-mat[0][path[0]])
                prev=0
                for a in path:
                    arrival=t+(mat[prev][a] if prev or not root else 0)
                    start=max(arrival,tw[a-1][0])
                    t=start+.05
                    if a<=50:ends[a]=t
                    elif typ[a-1]:
                        ride=60*((start if service else arrival)-ends[a-50])
                        times[a]=ride
                        count+=ride>min(70,60*mat[a-50][a]+30)+.006
                    else:late+=60*max(0,arrival-tw[a-1][1])
                    prev=a
            return times,count,late
        actual,count,cargo=rides(False,True)
        mid,_,_=rides(False,False)
        root,_,_=rides(True,False)
        check(not count,'physical ride violation')
        a=dict(source=src,arm=arm,i=i,seed=seed,passenger=len(root),actual=sum(actual.values()),arrival=sum(mid.values()),
               estimate=sum(root.values()),cargo=cargo,first_change=sum(abs(root[k]-mid[k])>.0001 for k in root),
               arrival_change=sum(abs(mid[k]-actual[k])>.0001 for k in root),affected=sum(abs(root[k]-actual[k])>.0001 for k in root),
               max_abs=max([abs(root[k]-actual[k]) for k in root]+[0]))
        buf.append((a,v,routes,cost))
        if len(buf)==64:batch(m,buf,logs);buf=[]
    if buf:batch(m,buf,logs)
    table(out/'root.csv',logs)
    n=0
    for src in ['P1','transfer','native']:
        z=[a for a in logs if a['source']==src];n+=len(z)
        print(src,len(z),sum(v['affected']>0 for v in z),
            [sum(v[k] for v in z) for k in 'passenger first_change arrival_change affected root_count_long root_count_excess'.split()],
            max(v['max_abs'] for v in z),max(abs(v['root_charge']-v['stored_charge']) for v in z),flush=True)
    check(n==576,'all')
if __name__=='__main__':
    out=HERE/sys.argv[1];check(out.parent==HERE and not out.exists(),'fresh');out.mkdir()
    main(out)
