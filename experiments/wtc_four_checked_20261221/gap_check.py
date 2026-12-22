"""Read-only audit of complete 25/50 batches. Outputs are diagnostic only."""
import csv
import ctypes as ct
import gzip
import json
from collections import Counter, defaultdict
from statistics import mean, median
from worker import tensors, first_solution
from protocol import (ROOT, HERE, SUPP, SIZES, config, dataset, read, record_path, sha, validate,
                      verify_inputs, write, replay, REPEATS, os, sys)

DEST = ROOT/'outputs/wtc_four_checked_20261221/formal'
OUT = DEST.parent/'gap_audit'
WARM = ROOT/'outputs/wtc_four_20261221/preflight_mac/initial.json.gz'


def table(name, records):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def common():
    """Recheck the stored insertion-only solutions even for as-yet unrun sizes."""
    verify_inputs()
    warm=json.load(gzip.open(WARM))
    counts=[]
    for n in SIZES:
        prof=config(n)['profile']
        records=warm['cases'][str(n)]
        assert len(records)==200
        for r,row in zip(records,dataset(n)[:-1]):
            assert (r['i'],r['scenario'])==(row['i'],row['scenario'])
            a=replay(row['sample'],r['actions'],n,prof)
            assert a['plan_sha']==r['plan_sha']
            counts.append(dict(n=n,i=r['i'],**a))
        print('Initial only',n,sum(x['total'] for x in counts if x['n']==n),n*200)
    table('initial_800.csv',counts)


def insert(s,p,n,order):
    import compare
    assert sorted(order)==list(range(1,n+1))
    data=s['depot']+[0.]*5
    for j in range(2*n):
        data+=s['loc'][j]+s['time_windows'][j]+[s[k][j] for k in ('demand_passenger','demand_cargo','node_type')]
    coeff=[1/p['energy_cost_raw'],1.5/p['passenger_delivery_delay_cost_raw'],
           2.5/p['cargo_delay_cost_raw'],60/p['vehicle_cost_norm']]
    engine=compare.lib.make_engine(n,(ct.c_double*len(data))(*data),(ct.c_double*4)(*coeff))
    try:
        output=(ct.c_int*(3*n+2))()
        score=compare.lib.solve(engine,(ct.c_int*n)(*order),output)
        seq=list(output[1:output[0]+1])
        assert abs(score-replay(s,seq,n,p)['objective'])<1e-5
        return seq
    finally:
        compare.lib.release_engine(engine)


def check(n):
    manifest=read(DEST/'manifest.json')
    assert not manifest['smoke'] and verify_inputs()==manifest['archive']
    assert all(sha(HERE/name)==digest for name,digest in manifest['sources'].items())
    assert sha(DEST/'insert.so')==manifest['library']
    run_id=sha(DEST/'manifest.json')
    os.environ['WTC_INSERT_LIB']=str(DEST/'insert.so')
    import compare
    assert (SUPP/'ga_sa/compare.py').samefile(compare.__file__)
    import decoder as drl
    from route_engine import RouteEngine,split_actions
    torch=drl.torch
    cfg=config(n)
    p,c=cfg['profile'],cfg['config']
    drl.ac.Config.set_normalization_profile(n,p)
    assert drl.ac.parameters(drl.ac.Config)==c and drl.ac.profile(n)==p
    rows=dataset(n)[:-1]
    warm=json.load(gzip.open(WARM))['cases'][str(n)]
    schedules=[]
    trials=[]
    seeds=set()
    errors=defaultdict(float)
    flags=[]
    for row in rows:
        i,s=row['i'],row['sample']
        initial,score=first_solution(s,c,p,n)
        assert warm[i]['scenario']==row['scenario'] and warm[i]['actions']==initial
        assert abs(score-replay(s,initial,n,p)['objective'])<1e-5
        plans=[('Initial',0,initial,{})]
        for m in ('DRL','GA','SA'):
            for r in range(REPEATS[m]):
                rec=read(record_path(DEST,n,i,m,r))
                validate(rec,row,m,r,p,run_id)
                if m!='DRL':
                    assert initial==rec['initial_actions'] and rec['seed'] not in seeds
                    seeds.add(rec['seed'])
                else:
                    order=[a for a in rec['actions'] if 1<=a<=n]
                    missed=sorted(set(range(1,n+1))-set(order),key=lambda x:(s['time_windows'][x-1][1],x))
                    if missed:
                        assert rec['actions'][-len(missed):]==[2*n+1]*len(missed)
                    rebuilt=insert(s,p,n,order+missed)
                    plans.append(('DRL_order_insert',0,rebuilt,{}))
                    trials.append(dict(i=i,scenario=row['scenario'],priority=order+missed,
                                       actions=rebuilt,missed=missed))
                plans.append((m,r,rec['actions'],rec))
        engine=RouteEngine(s,c,p)
        for m,r,seq,rec in plans:
            a=replay(s,seq,n,p)
            other=engine.cost(split_actions(seq,n))
            assert other and other['completed']==a['total'] and other['vehicles']==a['trips']
            errors['route_objective']=max(errors['route_objective'],abs(a['objective']-other['objective']))
            audit=drl.ac.audit(s,seq,drl.ac.audit_config(c,n,p['num_vehicles']))
            assert not audit['violations'] and not audit['unfulfilled'] and audit['completed']==a['total']
            stats=rec.get('stats',{})
            schedules.append((dict(n=n,i=i,method=m,r=r,**a,raw_cost=other['raw_cost'],
                elapsed=rec.get('elapsed_s',''),evals=stats.get('evaluations',''),seed=rec.get('seed',''),
                first_ms=stats['first_ns']/1e6 if 'first_ns' in stats else '',
                calls=stats.get('calls','')),seq))
    fields=dict(completed_orders='total',passenger_delivery_total='passenger',cargo_delivery_total='cargo',
                used_vehicles='trips',rejected_orders='unserved',passenger_delivery_on_time='ontime_pax',
                cargo_delivery_on_time='ontime_cargo',objective_total='objective',total_cost_raw='raw_cost',
                energy_cost_raw='energy',cargo_delay_minutes='cargo_late_min')
    for offset in range(0,len(schedules),48):
        batch=schedules[offset:offset+48]
        inp=drl.default_collate([tensors(rows[a['i']]['sample']) for a,seq in batch])
        pi=torch.nn.utils.rnn.pad_sequence([torch.tensor(seq) for a,seq in batch],batch_first=True,padding_value=0)
        with torch.no_grad():
            _,details=drl.MCVRPPDTW.get_costs(inp,pi,return_details=True)
        for j,(a,seq) in enumerate(batch):
            for k,field in fields.items():
                diff=abs(details[k][j].item()-a[field])
                errors[field]=max(errors[field],diff)
                assert diff<=(.02 if field in ('objective','raw_cost','energy','cargo_late_min') else 0), (a,k,diff)
            for k in ('passenger_pickup_hard_violations','passenger_total_ride_time_violations',
                      'passenger_excess_ride_time_violations','trip_overtime_penalty','unfulfilled_orders'):
                if details[k][j].item()!=0:
                    flags.append(dict(i=a['i'],method=a['method'],repeat=a['r'],key=k,
                                      value=details[k][j].item(),margin_s=a['margin_secs'],
                                      tensor_cost=details['objective_total'][j].item(),scalar_cost=a['objective']))
    write(OUT/f'tensor_flags_{n}.json',flags)
    print('All nonzero tensor flags',flags,flush=True)
    assert errors['route_objective']<1e-5 and len(seeds)==2000
    table(f'audit_{n}.csv',[a for a,_ in schedules])
    write(OUT/f'rebuilt_{n}.json',trials)
    metrics={}
    for m in ('DRL','DRL_order_insert','Initial','GA','SA'):
        group=[a for a,_ in schedules if a['method']==m]
        summary={k:mean(x[k] for x in group) for k in
                 ('total','passenger','cargo','trips','km','objective','ontime','ontime_cargo','cargo_late_min')}
        summary.update(records=len(group),served=sum(x['total'] for x in group),
                       pct=100*summary['total']/n,full=sum(x['total']==n for x in group))
        if m in ('GA','SA','DRL'):
            summary['mean_seconds']=mean(x['elapsed'] for x in group)
        if m in ('GA','SA'):
            summary.update(median_evals=median(x['evals'] for x in group),
                           median_first_ms=median(x['first_ms'] for x in group))
        metrics[m]=summary
        print(m,summary,flush=True)
    print('Max errors',dict(errors))
    write(OUT/f'check_{n}.json',dict(run_id=run_id,input_archive=manifest['archive'],
          check_sha=sha(HERE/'gap_check.py'),independent_seeds=len(seeds),max_errors=errors,tensor_flags=flags,
          formal_records=2200,diagnostic_records=400,metrics=metrics))


if __name__=='__main__':
    if sys.argv[1]=='initial':
        common()
    else:
        check(int(sys.argv[1]))
