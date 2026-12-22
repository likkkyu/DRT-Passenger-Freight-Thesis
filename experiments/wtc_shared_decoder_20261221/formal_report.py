"""Check a fixed snapshot of formal runs, never reading pilot/development scores.

Absent files leave the rate blank. A validated run with no on-time submission
counts as zero service. A candidate finishing after the cutoff cannot win.
"""
from collections import Counter
import csv
import fcntl
import math
import os
import statistics

from pilot import METHODS, SIZES, config, dataset, read, sha, verify_inputs, write
from protocol import CASES, ORIGINAL
from experiment import CAL, DEST, stamp
from budget import pair, validate
from formal_worker import REPEATS, check_files, recpath


COUNTS = {'DRL': 1, 'GA': REPEATS, 'SA': REPEATS}
EXPECTED = len(SIZES)*CASES*sum(COUNTS.values())
FRACTIONS = (.25,.5,1.)
DETAILS = ('n','i','method','repeat','scenario','seed','init_seed','started','cap_s',
           'elapsed_s','cpu_s','overrun_s','completed','unique','late','no_submit',
           'generations','proposals','accepted','reference_match','submit_s','plan_sha',
           'total','passenger','cargo','pn','cn','ontime','trips','km','objective')


def csv_file(path, rows, fields=None):
    tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    with tmp.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp,path)


def detail(row, rec):
    n, method, winner = rec['n'], rec['method'], rec['best']
    assert math.isfinite(rec['elapsed_s']) and math.isfinite(rec['cpu_s']) and rec['cpu_s']>=0
    assert rec['no_submit'] == (winner is None)
    item = {k:rec.get(k) for k in DETAILS}
    item['overrun_s'] = max(0,rec['elapsed_s']-rec['cap_s'])
    for key in {'GA':('generations',),'SA':('proposals','accepted'),'DRL':()}[method]:
        item[key] = rec['stats'][key]
    if winner is None:
        pn = sum(int(t) for t in row['sample']['node_type'][:n])
        item.update(total=0, passenger=0, cargo=0, ontime=0, pn=pn, cn=n-pn,
                    submit_s=None, plan_sha=None, objective=None, trips=None, km=None)
    else:
        for key in ('total','passenger','cargo','pn','cn','ontime','trips','km','plan_sha'):
            item[key] = winner['audit'][key]
        item.update(submit_s=winner['submit_ns']/1e9,objective=winner['score'])
    if method=='DRL' and 'reference' in row and winner is not None:
        assert item['plan_sha']==row['reference']['plan_sha']
        assert winner['calls']==row['reference']['calls']
    return item


def aggregate(n, method, cap, entries, cohort, size):
    rows = [r for r in entries if r['i']<size]
    repeats = COUNTS[method]
    counts = Counter(r['i'] for r in rows)
    covered = sum(counts[i]==repeats for i in range(size))
    def avg(key):
        return statistics.fmean(r[key] for r in rows) if rows and rows[0][key] is not None else None
    result = dict(cohort=cohort,n=n,method=method,cap_s=cap,required=size,complete_cases=covered,
                  records=len(rows),expected=size*repeats,missing=size*repeats-len(rows),
                  no_submit=sum(r['no_submit'] for r in rows),late_candidates=sum(r['late'] for r in rows),
                  elapsed_sum_s=sum(r['elapsed_s'] for r in rows),mean_s=avg('elapsed_s'),
                  mean_cpu_s=avg('cpu_s'),mean_overrun_s=avg('overrun_s'),
                  mean_eligible=avg('completed'),mean_unique=avg('unique'),
                  mean_generations=avg('generations'),mean_moves=avg('proposals'),
                  mean_accepted=avg('accepted'),service_pct=None,passenger_pct=None,cargo_pct=None,
                  ontime_pct=None,mean_trips=None,mean_km=None,mean_objective=None)
    if covered==size:
        # Equal repeat counts make this exactly the mean of within-case means.
        assert len(rows)==size*repeats
        result.update(service_pct=100*avg('total')/n,ontime_pct=100*avg('ontime')/n)
        for kind, denominator in (('passenger','pn'), ('cargo','cn')):
            if avg(denominator):
                result[kind+'_pct'] = 100*avg(kind)/avg(denominator)
        if not result['no_submit']:
            result.update(mean_trips=avg('trips'),mean_km=avg('km'),mean_objective=avg('objective'))
    return result


def cutoff(trace, seconds):
    """Select by minimum objective with the same first-on-tie policy as the worker."""
    prefix = [x for x in trace if x[0]<=round(seconds*1e9)]
    win = min(prefix,key=lambda x:x[1],default=None)
    return (len(prefix),len({x[3] for x in prefix}),win[2] if win else 0,win[1] if win else None)


def sensitivity(metrics, selections, fraction):
    n = metrics['n']
    count = metrics['records']
    done = not metrics['missing']
    assert len(selections)==count
    empty = sum(obj is None for k,u,served,obj in selections)
    avg = lambda j: statistics.fmean(r[j] for r in selections) if count else None
    result = {k:metrics[k] for k in ('cohort','n','method','complete_cases','required',
                                    'records','expected','missing')}
    result.update(fraction=fraction,cutoff_s=metrics['cap_s']*fraction,no_submit=empty,
                  mean_eligible=avg(0),mean_unique=avg(1),
                  service_pct=100*avg(2)/n if done else None,
                  mean_objective=avg(3) if done and not empty else None)
    if fraction==1:
        for name in ('no_submit','mean_eligible','mean_unique','service_pct','mean_objective'):
            assert result[name]==metrics[name], name
    return result


def snapshot(out):
    manifest = DEST/'manifest.json'
    run_id = sha(manifest)
    plan = read(manifest)
    check_files(plan)
    assert plan['inputs']==verify_inputs()
    assert plan['budgets_s']==read(CAL/'budgets.json')['budgets_s']
    assert tuple(plan['endpoints'])==FRACTIONS and plan['target']==EXPECTED
    started = stamp()
    files = set((DEST/'raw').rglob('*.json'))
    details, metrics, curves = [], [], []
    matrices = {'original260':[], 'all200':[]}
    for n in SIZES:
        cap = plan['budgets_s'][str(n)]
        assert cap>0
        by_method = {m:[] for m in METHODS}
        slices = {(m,f):[] for m in METHODS for f in FRACTIONS}
        if any(path.parent==DEST/'raw'/str(n) for path in files):
            profile = config(n)['profile']
            for row in dataset(n)[:CASES]:
                paired = {}
                for method in METHODS:
                    for r in range(COUNTS[method]):
                        path = recpath(n,row['i'],method,r)
                        if path not in files:
                            continue
                        files.remove(path)
                        rec = read(path)
                        try:
                            validate(row,rec,method,r,cap,run_id,False,profile)
                            item = detail(row,rec)
                            paired[method,r] = rec
                            if ('GA',r) in paired and ('SA',r) in paired:
                                pair(paired['GA',r],paired['SA',r])
                        except Exception as exc:
                            raise ValueError(f'Validation failed at {path}') from exc
                        by_method[method].append(item)
                        for f in FRACTIONS:
                            slices[method,f].append((row['i'],cutoff(rec['trace'],cap*f)))
                        details.append(item)
        for cohort,size in [('original260',ORIGINAL[n]),('all200',CASES)]:
            line = dict(n=n,cases=size)
            for method in ('GA','SA','DRL'):
                result = aggregate(n,method,cap,by_method[method],cohort,size)
                metrics.append(result)
                for f in FRACTIONS:
                    values = [x for i,x in slices[method,f] if i<size]
                    curves.append(sensitivity(result,values,f))
                pct = result['service_pct']
                line[method] = '待核对' if pct is None else f'{pct:.2f}%'
            matrices[cohort].append(line)
    if files:
        raise ValueError(f'Unexpected file in formal records: {min(files)}')
    assert sha(manifest)==run_id
    progress = [r for r in metrics if r['cohort']=='all200']
    refs = sum(r['reference_match'] is True for r in details
               if r['method']=='DRL' and r['i']<ORIGINAL[r['n']])
    complete = len(details)==EXPECTED
    assert not complete or refs==sum(ORIGINAL.values())
    errors = len(list((DEST/'errors').glob('*.json')))
    status = dict(run_id=run_id,snapshot=started,updated=stamp(),complete=complete,
                  state='complete' if complete else 'partial',records=len(details),expected=EXPECTED,
                  missing=EXPECTED-len(details),original_drl_checked=refs,
                  original_drl_reproduced=refs==sum(ORIGINAL.values()),
                  no_submit=sum(r['no_submit'] for r in progress),
                  late_candidates=sum(r['late_candidates'] for r in progress),
                  prior_errors=errors,requires_review=bool(errors),progress=progress)
    csv_file(out/'details.csv',details,DETAILS)
    csv_file(out/'metrics.csv',metrics)
    csv_file(out/'sensitivity.csv',curves)
    csv_file(out/'progress.csv',progress)
    for name,rows in matrices.items():
        csv_file(out/(name+'.csv'),rows)
    write(out/'status.json',status)
    print(f"{len(details)} / {EXPECTED} checked, {status['no_submit']} no on-time submission, "
          f"{status['late_candidates']} late candidates excluded, {errors} error files. {out}")
    return complete and not errors


def report():
    if not (DEST/'manifest.json').is_file():
        raise FileNotFoundError('Formal manifest missing')
    out = DEST/'summary'
    out.mkdir(exist_ok=True)
    with (out/'report.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            return snapshot(out)
        except Exception as exc:
            write(out/'status.json',dict(state='failed',updated=stamp(),complete=False,
                                          requires_review=True,error=repr(exc)))
            raise


if __name__=='__main__':
    report()
