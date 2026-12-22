"""Validate every case before reporting. Missing cells retain their denominator."""
from protocol import *
import csv
import fcntl
import statistics
import numpy as np

def table(p,rows,fields):
    tmp=p.with_name(p.name+f'.{os.getpid()}.tmp')
    with tmp.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp,p)

def interval(a):
    return [float(x) for x in np.percentile(a,[2.5,97.5])]

def cell(rows,weights,n,m,cohort):
    # Each scenario contributes once after averaging across the prescribed seeds.
    def arr(k):
        return np.array([np.mean([r['audit'][k] for r in sub]) for sub in rows])
    size=len(rows)
    completed=arr('total')
    service=100*completed/n
    all_runs=[r for sub in rows for r in sub]
    times=np.array([r['elapsed_s'] for r in all_runs])
    lo,hi=interval(weights@service/size)
    val=dict(cohort=cohort,n=n,method=m,scenarios=size,runs=len(all_runs),
             orders=n*size,served_seed_avg=completed.sum(),service_pct=service.mean(),
             low_pct=lo,high_pct=hi,passenger_pct=100*arr('passenger').sum()/arr('pn').sum(),
             cargo_pct=100*arr('cargo').sum()/arr('cn').sum(),ontime_pct=100*arr('ontime').sum()/(size*n),
             ontime_cargo_pct=100*arr('ontime_cargo').sum()/arr('cn').sum(),
             late_cargo_per_case=(arr('cargo')-arr('ontime_cargo')).mean(),
             cargo_late_min=arr('cargo_late_min').mean(),trips=arr('trips').mean(),
             km=arr('km').mean(),energy=arr('energy').mean(),co_km=arr('co_km').mean(),
             objective=arr('objective').mean(),seconds=times.mean(),p95_seconds=np.percentile(times,95),
             cpu_s=np.mean([r['cpu_s'] for r in all_runs]))
    return val,service

def report(dest):
    with (dest/'summary.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        return locked_report(dest)

def locked_report(dest):
    run=read(dest/'manifest.json')
    assert run['smoke'] is False and run['archive']==verify_inputs()
    assert all(sha(HERE/key)==h for key,h in run['sources'].items())
    run_id=sha(dest/'manifest.json')
    assert run['formal_repeats']==REPEATS
    detail=[]
    rep_stats=[]
    replayed=0
    items=[]
    deltas=[]
    differences=[]
    progress=[]
    complete=True
    scip_cases=run['scip_cases']
    expected=sum((scip_cases if m=='SCIP' else CASES)*count for m,count in REPEATS.items())*len(SIZES)
    out=dest/'summary'
    out.mkdir(exist_ok=True)
    matrices={k:[] for k in ('all200','original260','first30','added70','all100','fresh100')}
    for n in SIZES:
        registry=dataset(n)
        profile=config(n)['profile']
        groups={m:{} for m in REPEATS}
        for row in registry[:CASES]:
            i=row['i']
            starts=set()
            for m,count in REPEATS.items():
                if m=='SCIP' and i>=scip_cases:
                    continue
                batch=[]
                for r in range(count):
                    path=record_path(dest,n,i,m,r)
                    if not path.exists():
                        continue
                    rec=read(path)
                    audit=validate(rec,row,m,r,profile,run_id)
                    batch.append(rec)
                    stats=rec['stats']
                    part={key:rec[key] for key in ('n','i','scenario','method','repeat','seed','elapsed_s','cpu_s')}
                    part.update(audit,tensor_objective=stats.get('tensor_objective',''),
                                parallel_workers=rec['parallel_workers'],data_seed=row['data_seed'],within_batch=row['within_batch'])
                    extra=dict(status=stats.get('status','ok'),calls=stats.get('calls',''),
                               evaluations=stats.get('evaluations',''),reference_match=stats.get('reference_match',''),
                               served_delta=stats.get('served_delta',''),insertion_s='',build_s='',solve_s='',
                               initial_total='',improved_objective='',primal='',dual='',gap_fraction='',nodes='')
                    if m=='DRL' and 'reference' in row:
                        replayed+=1
                    if m=='SCIP':
                        initial=rec['warm_audit']
                        starts.add(initial['plan_sha'])
                        extra.update(insertion_s=stats['insertion_s'],build_s=stats['build_seconds'],
                            solve_s=stats['solve_seconds'],initial_total=initial['total'],
                            improved_objective=initial['objective']-audit['objective'],primal=stats['primal_bound'],
                            dual=stats['dual_bound'] if abs(stats['dual_bound'])<1e19 else '',
                            gap_fraction=stats['gap'] if stats['gap']<1e19 else '',nodes=stats['nodes'])
                    elif m in ('GA','SA'):
                        initial=replay(row['sample'],rec['initial_actions'],n,profile)
                        starts.add(initial['plan_sha'])
                        extra.update(initial_total=initial['total'],improved_objective=initial['objective']-audit['objective'])
                    elif stats.get('reference_match') is False:
                        differences.append(dict(n=n,i=i,**row['reference'],new_sha=audit['plan_sha'],
                                                new_total=audit['total'],new_calls=stats['calls']))
                    detail.append(dict(**part,**extra))
                if len(batch)==count:
                    groups[m][i]=batch
                    if count>1:
                        service=[100*x['audit']['total']/n for x in batch]
                        objective=[x['audit']['objective'] for x in batch]
                        rep_stats.append(dict(n=n,i=i,scenario=row['scenario'],method=m,runs=count,
                            service_mean_pct=statistics.mean(service),service_sd_pp=statistics.stdev(service),
                            objective_mean=statistics.mean(objective),objective_sd=statistics.stdev(objective)))
            assert len(starts)<=1,('inconsistent starting plans',n,i)
        for m,g in groups.items():
            required=scip_cases if m=='SCIP' else CASES
            progress.append(dict(n=n,method=m,complete_cases=len(g),required=required,
                                 missing=[i for i in range(required) if i not in g]))
            complete=complete and len(g)==required
        for name,ids in [('all200',range(CASES)),('fresh100',range(100,CASES)),('all100',range(100)),('original260',range(ORIGINAL[n])),
                         ('first30',range(30)),('added70',range(30,100))]:
            rng=np.random.default_rng(202612210+n+ids.start+ids.stop)
            weights=rng.multinomial(len(ids),np.full(len(ids),1/len(ids)),size=BOOTSTRAPS).astype(float)
            line=dict(n=n,cases=len(ids))
            rates={}
            for m,g in groups.items():
                if m=='SCIP' and (ids.stop>scip_cases or (name=='original260' and scip_cases<100)):
                    continue
                line[m]='待核对'
                if all(i in g for i in ids):
                    v,rates[m]=cell([g[i] for i in ids],weights,n,m,name)
                    line[m]=f"{v['service_pct']:.2f}%"
                    items.append(v)
            matrices[name].append(line)
            if 'DRL' in rates:
                for m in ('GA','SA','SCIP'):
                    if m not in rates:
                        continue
                    diff=rates['DRL']-rates[m]
                    lo,hi=interval(weights@diff/len(ids))
                    deltas.append(dict(cohort=name,n=n,drl_minus=m,cases=len(ids),delta_pp=diff.mean(),
                        low_pp=lo,high_pp=hi,wins=int((diff>1e-9).sum()),ties=int((abs(diff)<=1e-9).sum()),
                        losses=int((diff< -1e-9).sum())))
    for k,rows in matrices.items():
        table(out/(k+'.csv'),rows,list(rows[0]))
    for name,rows in [('details',detail),('repeat_stats',rep_stats),('metrics',items),('paired',deltas),('drl_differences',differences)]:
        table(out/(name+'.csv'),rows,list(rows[0]) if rows else ['n'])
    reproduced=replayed==sum(ORIGINAL.values()) and not differences
    assert complete==(len(detail)==expected)
    write(out/'status.json',dict(complete=complete,original_drl_checked=replayed,
          original_drl_reproduced=reproduced,requires_review=bool(differences),records=len(detail),expected=expected,progress=progress,
          drl_differences=len(differences),prior_errors=len(list((dest/'errors').glob('*.json'))),
          run_id=run_id))
    print('Complete:',complete,'Runs:',len(detail),'/',expected,'DRL reference differences:',len(differences))
    print(out/'all200.csv',out/'first30.csv')
    return complete and reproduced
