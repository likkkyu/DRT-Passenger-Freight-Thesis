"""Isolated scoring probes on immutable input actions. No training or decoding."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import sys,math,json,types,hashlib,subprocess,time
from pathlib import Path
from collections import defaultdict
P=Path(__file__).resolve().parent
ROOT=P.parents[1]
W=P.parent/'thesis_static_windows_20261222'
sys.path.insert(0,str(W))
from score import freeze, cases, Archive, C, check, sha, rows, table, cargo_fee
from core import trips,Instance
GIT='6af5ca0dffebdb717d277e69f0f872af09e51020'
HASH=['b28ed8499fc7a8c2f3b733785d958cce429605c63674857441ef7e1e071edb85',
      '7e2577e87f66924fc993f6ca78ecc27581df57491cdf7b72388303f210eea97c']
def outdir(name):
    out=P/name
    check(out.parent==P and not out.exists(),'fresh directory')
    out.mkdir()
    return out

def sources():
    old=subprocess.check_output(['git','show',GIT+':problem_mcvrptw_v2.py'],cwd=ROOT)
    current=(ROOT/'problem_mcvrptw_v2.py').read_bytes()
    modules=[]
    for title,buf,h in zip(('July','current'),(old,current),HASH):
        check(hashlib.sha256(buf).hexdigest()==h,'source',title)
        m=types.ModuleType(title)
        m.__file__=str(ROOT/'problem_mcvrptw_v2.py')
        exec(compile(buf,m.__file__,'exec'),m.__dict__)
        modules.append(m)
    return modules

def verify_inputs():
    freeze()
    for line in (W/'SHA256SUMS').read_text().splitlines():
        h,f=line.split('  ',1)
        check(sha(W/f)==h,'input',f)
    return {n:Archive(C/'closed').config(n)['profile'] for n in (25,50,100,200)}

def expected(ins,seq,ref,p):
    n=ins.n
    routes=list(trips(n,seq))
    reject=seq.count(2*n+1)
    check(bool(routes) and routes[0][0]==next(a for a in seq if a!=2*n+1),'leading')
    k=p['energy_cost_raw']
    records=[]
    delta=0.
    for idx,path in enumerate(routes):
        b=ins.replay(path)
        # Legacy arc load is measured just before serving the source of this arc.
        # For each outgoing arc sum the negative of its source's signed demand.
        lag=-.18/10000*sum(ins.d(a,d)*(65*ins.pax[a]+ins.kg[a]) for a,d in zip(path,path[1:]+[0]))
        delta+=lag
        km=ins.d(0,path[0])
        ot=max(0,b['end']-10-3)*200
        diff=ot-.18*km/k
        records.append((diff,ot,km,b))
    first=records[0]
    hi=max(range(len(routes)),key=lambda j:records[j][0])
    lo=min(range(len(routes)),key=lambda j:records[j][0])
    km=sum(t[3]['km'] for t in records)
    en=sum(t[3]['energy'] for t in records)
    late=sum(t[3]['minutes'] for t in records)
    cnt=sum(len(v)//2 for v in routes)
    check(cnt+reject==n and len(routes)==int(ref['trips']) and reject==int(ref['rejected']),'volume')
    correct=575*reject+en/k+len(routes)*60/p['vehicle_cost_norm']+2.5*cargo_fee(late)/p['cargo_delay_cost_raw']
    check(abs(correct-float(ref['J']))<1e-6 and abs(late-float(ref['total_late']))<1.e-6,'reference')
    def value(j):return correct+delta/k+records[j][0]
    # Only reorder completed depot-delimited blocks for a cost-function probe.
    alt=sum((routes[j]+[0] for j in [hi]+[q for q in range(len(routes)) if q!=hi]),[])+[2*n+1]*reject
    result=dict(n_trips=len(routes),completed=cnt,rejected=reject,km=km,energy=en,late=late,
        first_km=first[2],first_start=first[3]['depart'],first_end=first[3]['end'],
        first_duration=first[3]['end']-first[3]['depart'],lag_energy=delta,
        energy_diff=delta-.18*first[2],false_ot=first[1],highest_ot=records[hi][1],
        high_index=hi,high_km=records[hi][2],low_index=lo,eligible_ot=sum(t[1]>0 for t in records),
        score_ref=correct,score_july=value(0),score_prefix=correct+delta/k,
        score_hi=value(hi),score_lo=value(lo),width=value(hi)-value(lo))
    return result,alt

def torch_score(m,x,seq,p):
    import torch
    n=p['graph_size']
    m.Config.set_normalization_profile(n,p)
    batch={k:torch.tensor([v[k] for v in x],dtype=torch.float32)
           for k in ['depot','loc','time_windows','node_type','demand_passenger','demand_cargo']}
    length=max(map(len,seq))
    pi=torch.tensor([v+[0]*(length-len(v)) for v in seq],dtype=torch.long)
    with torch.inference_mode():
        score,d=m.MCVRPPDTW.get_costs(batch,pi,return_details=True)
    keys='completed_orders active_rejected_orders unfulfilled_orders used_vehicles total_distance energy_cost_raw cargo_delay_minutes trip_overtime_penalty passenger_pickup_hard_violations passenger_excess_ride_time_violations passenger_total_ride_time_violations passenger_delivery_delay_minutes'.split()
    g={k:d[k].tolist() for k in keys}
    return [dict(J=y,**{k:g[k][j] for k in keys}) for j,y in enumerate(score.tolist())]

def perform(buf,modules,p):
    old,current=modules
    x,seq,alt,rows0=zip(*buf)
    variants=[('july',old,seq),('prefix',old,[[0]+a for a in seq]),('hi',old,alt),('ref',current,seq),('rot',current,alt)]
    for name,m,actions in variants:
        raw=torch_score(m,x,actions,p)
        for r,v in zip(rows0,raw):
            pref=name+'_'
            check(v['completed_orders']==r['completed'] and v['active_rejected_orders']==r['rejected'] and
                  v['unfulfilled_orders']==0 and v['used_vehicles']==r['n_trips'],'coverage',name,r['n'],r['i'])
            miss=r['first_km'] if name=='july' else (r['high_km'] if name=='hi' else 0)
            target=r['score_ref' if name=='rot' else 'score_'+name]
            en=r['energy']+(r['lag_energy'] if m is old else 0)-.18*miss
            ot=r['false_ot'] if name=='july' else (r['highest_ot'] if name=='hi' else 0)
            r.update({pref+'J':v['J'],pref+'err':v['J']-target,pref+'dist':v['total_distance'],pref+'en':v['energy_cost_raw'],
                pref+'ot':v['trip_overtime_penalty'],pref+'late_diff':v['cargo_delay_minutes']-r['late'],
                pref+'pax':sum(v[k] for k in v if 'violations' in k),pref+'pax_delay':v['passenger_delivery_delay_minutes']})
            check(abs(v['total_distance']-r['km']+miss)<.001 and abs(v['energy_cost_raw']-en)<.0005
                 and abs(v['trip_overtime_penalty']-ot)<.005 and abs(r[pref+'late_diff'])<.12
                 and abs(r[pref+'err'])<.02,'check',name,r['n'],r['i'],r['method'],r[pref+'err'],
                 r[pref+'late_diff'],v['trip_overtime_penalty']-ot,v['energy_cost_raw']-en)
    return rows0

def main(out,src):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    start=time.monotonic()
    profiles=verify_inputs()
    mods=sources()
    data=W/('formal_a' if src=='formal' else 'dev_a')
    refs={(int(r['n']),int(r['i']),r['model'],int(r['rep'])):r for r in rows(data/'runs.csv')}
    buf=[]
    logs=[]
    def flush():
        if not buf:return
        logs.extend(perform(buf,mods,profiles[buf[0][3]['n']]))
        buf.clear()
        print(len(logs),round(time.monotonic()-start,2),flush=True)
    for n,i,x,arms in cases(src):
        if buf and buf[0][3]['n']!=n:flush()
        ins=Instance(x,n)
        for (m,j),v in arms.items():
            a=v['actions']
            h=hashlib.sha256(json.dumps(a).encode()).hexdigest()
            vals,alt=expected(ins,a,refs.pop((n,i,m,j)),profiles[n])
            buf.append((x,a,alt,dict(n=n,i=i,method=m,rep=j,actions_sha256=h,**vals)))
            if len(buf)>=128:flush()
    flush()
    check(not refs,'missing')
    table(out/'runs.csv',logs)
    (out/'meta.json').write_text(json.dumps(dict(sources=HASH,commit=GIT,profiles=profiles,
      torch=torch.__version__,python=sys.version,stage=src,elapsed=time.monotonic()-start,
      code=sha(P/'probe.py'),upstream=sha(W/'SHA256SUMS'),count=len(logs)),indent=2)+'\n')
if __name__=='__main__':main(outdir(sys.argv[1]),sys.argv[2])
