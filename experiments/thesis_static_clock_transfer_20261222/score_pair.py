"""Load the workspace's existing timing candidate only into a disposable interpreter."""
from decode import *
import importlib.util
import problem_mcvrptw_v2 as root_module
from contextlib import contextmanager
sys.path.insert(0,str(D.parent/'thesis_static_score_replay_20261222'))
import probe
@contextmanager
def candidate():
    p=ROOT/'experiments/sensitivity_20261030/timing_candidate.py'
    base=MCVRPPDTW.get_costs;clock=MCVRPPDTW._compute_time_and_delay
    module=importlib.util.spec_from_file_location('comparison_clock',p)
    m=importlib.util.module_from_spec(module);module.loader.exec_module(m)
    try:
        m.install()
        yield MCVRPPDTW.get_costs
    finally:
        MCVRPPDTW.get_costs=staticmethod(base)
        MCVRPPDTW._compute_time_and_delay=staticmethod(clock)
def score(batch,act,func):
    with torch.no_grad():j,out=func(batch,act,return_details=True)
    keys='completed_orders active_rejected_orders unfulfilled_orders used_vehicles total_distance energy_cost_raw cargo_delay_minutes passenger_delivery_delay_minutes passenger_ride_time_minutes_total passenger_total_ride_time_violations passenger_excess_ride_time_violations trip_overtime_penalty'.split()
    short='done rejected missed trips km energy cargo pax ride long excess overtime'.split()
    vals={q:out[k].tolist() for q,k in zip(short,keys)}
    return [dict(J=t,**{k:v[i] for k,v in vals.items()}) for i,t in enumerate(j.tolist())]
def dual(batch,actions):
    length=max(map(len,actions))
    u=torch.tensor([a+[0]*(length-len(a)) for a in actions])
    original=score(batch,u,MCVRPPDTW.get_costs)
    with candidate() as func:
        alt=score(batch,u,func)
    for a,b in zip(original,alt):
        for k in ('done','rejected','missed','trips','km','energy'):
            check(abs(a[k]-b[k])<.005,'structure changed',k,a[k],b[k])
    return original,alt
def formal(out):
    verify_files()
    profiles=probe.verify_inputs()
    for src in ('dev','formal'):
        refs={(int(r['n']),int(r['i']),r['method'],int(r['rep'])):r for r in rows(probe.P/src/'runs.csv')}
        logs=[];buf=[];start=time.monotonic()
        def flush():
            if not buf:return
            n=buf[0][0][0]
            Config.set_normalization_profile(n,profiles[n])
            batch={k:torch.tensor([x[k] for key,x,act in buf],dtype=torch.float32) for k in ('depot','loc','node_type','time_windows','demand_passenger','demand_cargo')}
            base,new=dual(batch,[act for key,x,act in buf])
            for (key,x,act),a,b in zip(buf,base,new):
                p=refs.pop(key)
                check(hashlib.sha256(json.dumps(act).encode()).hexdigest()==p['actions_sha256'],'actions')
                check(abs(a['J']-float(p['score_ref']))<.001,'reference',key)
                logs.append(dict(n=n,i=key[1],method=key[2],rep=key[3],orig=a['J'],alt=b['J'],ref=p['score_ref'],
                    **{'diff_'+k:b[k]-v for k,v in a.items()}))
            buf.clear()
            if len(logs)%1024==0:print(src,len(logs),round(time.monotonic()-start,2),flush=True)
        for n,i,x,arms in probe.cases(src):
            if buf and buf[0][0][0]!=n:flush()
            for (method,j),a in arms.items():
                buf.append(((n,i,method,j),x,a['actions']))
                if len(buf)==128:flush()
        flush()
        check(not refs,'incomplete')
        table(out/(src+'.csv'),logs)
        print(src,len(logs),max(abs(v['diff_J']) for v in logs),round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':formal(fresh(sys.argv[1]))
