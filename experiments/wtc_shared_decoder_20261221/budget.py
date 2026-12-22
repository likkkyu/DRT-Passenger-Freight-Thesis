"""Check the new development sample, then derive budgets without inspecting test outcomes."""
import csv
import json
import math
import random
import statistics
from experiment import (CAL, DEV_LIMIT, DEV_COUNT, HERE, METHODS, SIZES, POPULATION,
                        read, write, sha, dataset, digest, seeds, replay, config,
                        verify_inputs, source_hashes, pilot)


def percentile75(values):
    return statistics.quantiles(values,n=4,method='inclusive')[2]


def validate(row,rec,method,repeat,cap,run_id,development,profile):
    n,i=row['n'],row['i']
    assert rec['run_id']==run_id and rec['scenario']==row['scenario']
    assert (rec['n'],rec['i'],rec['method'],rec['repeat'])==(n,i,method,repeat)
    assert rec['development']==development and cap==rec['cap_s']
    assert rec['elapsed_s']>0 and 0<=rec['max_score_gap']<.02
    trace=rec['trace']
    assert all(x[0]>0 and math.isfinite(x[1]) and 0<=x[2]<=n for x in trace)
    assert all(x[0]<y[0] for x,y in zip(trace,trace[1:]))
    assert not trace or trace[-1][0]/1e9<=rec['elapsed_s']
    eligible=[x for x in trace if x[0]<=cap*10**9]
    assert len(eligible)==rec['completed'] and len(trace)-len(eligible)==rec['late']<=1
    assert len({x[3] for x in eligible})==rec['unique']
    assert (not eligible)==rec['no_submit']==(rec['best'] is None)
    if eligible:
        best=rec['best']
        audit=replay(row['sample'],best['actions'],n,profile)
        assert best['audit']==audit and abs(best['score']-audit['objective'])<.02
        assert [best['submit_ns'],best['score'],audit['total'],audit['plan_sha'][:20]]==min(eligible,key=lambda x:x[1])
    if method=='DRL':
        assert len(trace)==1 and rec['seed'] is None and rec['reference_match'] is not False
        if 'reference' in row:
            assert rec['reference_match'] and trace[0][3]==row['reference']['plan_sha'][:20]
    else:
        init,seed=seeds(n,i,repeat,method,development)
        assert init==rec['init_seed'] and seed==rec['seed']
        assert not trace or rec['init_sha']==digest(pilot.initial(n,init))
        stats=rec['stats']
        # Recheck the move accounting with the exact sequence of submitted scores.
        it=iter(eligible)
        def scored(order):
            step=next(it,None)
            return None if step is None else step[1]
        assert pilot.search(method,n,random.Random(seed),init,scored)==stats and next(it,None) is None
        if method=='GA':
            assert stats['offspring']==max(0,len(eligible)-POPULATION)
            assert stats['generations']==stats['offspring']//(POPULATION-1)
        else:
            assert stats['proposals']==max(0,len(eligible)-1)
            assert 0<=stats['changed']<=stats['accepted']<=stats['proposals']
    return eligible


def pair(a,b):
    assert a['method']=='GA' and b['method']=='SA'
    assert a['init_seed']==b['init_seed'] and a['seed']!=b['seed']
    assert a['scenario']==b['scenario'] and a['repeat']==b['repeat']
    if a['trace'] and b['trace']:
        assert a['init_sha']==b['init_sha'] and a['trace'][0][1:]==b['trace'][0][1:]


def derive():
    manifest=CAL/'manifest.json'
    plan=read(manifest)
    assert plan['inputs']==verify_inputs() and plan['sources']==source_hashes()
    assert plan['pop']==POPULATION==8 and plan['dev_count']==DEV_COUNT==4
    known={row['scenario'] for n in SIZES for row in dataset(n)}
    assert len(known)==804
    details=[]
    estimates={}
    sources={}
    for n in SIZES:
        assert plan['limits_s'][str(n)]==DEV_LIMIT[n]
        data=CAL/f'data_{n}.json'
        assert sha(data)==plan['files'][str(n)]
        warm=plan['warm'][str(n)]
        assert warm not in known
        known.add(warm)
        profile=config(n)['profile']
        timings={m:[] for m in METHODS}
        rows=read(data)
        assert len(rows)==DEV_COUNT
        for i,row in enumerate(rows):
            assert row['i']==i and n==row['n']
            assert row['scenario']==digest(row['sample']) and row['scenario'] not in known
            known.add(row['scenario'])
            group={}
            for m in METHODS:
                path=CAL/'raw'/str(n)/f'{i}_{m}.json'
                sources[str(path.relative_to(CAL))]=sha(path)
                rec=group[m]=read(path)
                eligible=validate(row,rec,m,0,DEV_LIMIT[n],sha(manifest),True,profile)
                assert eligible,('No eligible plan in calibration',n,i,m)
                avg=rec['elapsed_s']/len(rec['trace'])
                timings[m].append(avg)
                stats=rec['stats']
                checkpoints={}
                for fraction in (.25,.5,1.):
                    prefix=[x for x in eligible if x[0]<=DEV_LIMIT[n]*fraction*1e9]
                    win=min(prefix,key=lambda x:x[1],default=None)
                    tag=str(int(fraction*100))
                    checkpoints['objective_'+tag]=win[1] if win else ''
                    checkpoints['served_'+tag]=win[2] if win else ''
                details.append(dict(n=n,i=i,method=m,cap=DEV_LIMIT[n],elapsed=rec['elapsed_s'],
                        s_per_evaluation=avg,first=eligible[0][0]/1e9,eligible=len(eligible),late=rec['late'],
                        unique=rec['unique'],generations=stats.get('generations','') if m=='GA' else '',
                        moves=stats.get('proposals','') if m=='SA' else '',
                        accepted=stats.get('accepted','') if m=='SA' else '',
                        changed=stats.get('changed','') if m=='SA' else '',
                        **checkpoints,scenario=row['scenario']))
            pair(group['GA'],group['SA'])
        drl=max(timings['DRL'])
        ga,sa=[percentile75(timings[m]) for m in ('GA','SA')]
        limit=5*math.ceil(max(4*drl,92*ga,101*sa)/5)
        estimates[n]=dict(cap_s=limit,drl_max=drl,ga_p75=ga,sa_p75=sa,
                          projected_ga_generations=(math.floor(limit/ga)-8)//7,
                          projected_sa_moves=math.floor(limit/sa)-1)
        print(n,estimates[n])
    assert len(known)==824
    with (CAL/'calibration.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(details[0]))
        w.writeheader()
        w.writerows(details)
    result=dict(calibration=sha(manifest),script=sha(HERE/'budget.py'),records=sources,
                formal_overlap=0,paired_initials=16,rule=plan['rule'],estimates=estimates,
                budgets_s={n:d['cap_s'] for n,d in estimates.items()})
    out=CAL/'budgets.json'
    if out.exists():
        assert read(out)==json.loads(json.dumps(result))
    else:
        write(out,result)
    return result


if __name__=='__main__':
    derive()
