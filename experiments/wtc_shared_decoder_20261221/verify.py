"""Audit saved pilot records. This program does not run inference or optimization."""
import csv
import random
from pathlib import Path
import sys
from pilot import (CAP, HERE, OUTPUT, METHODS, POP, SEED, initial, search,
                   token_ids, config, dataset, read, sha, verify_inputs, ROOT,
                   replay, write)
sys.path.insert(0,str(ROOT/'experiments/hard4_lns_20261106'))
from route_engine import RouteEngine, split_actions


def check_deadline(rec):
    history=rec['history']
    times=[x['submit_ns'] for x in history]
    assert times and all(0<a<b for a,b in zip(times,times[1:]))
    assert 0<times[-1]/1e9<=rec['elapsed_s']
    assert rec['cap_s']==CAP[rec['n']]
    eligible=[i for i,t in enumerate(times) if t<=CAP[rec['n']]*10**9]
    assert all(x['on_time']==(i in eligible) for i,x in enumerate(history))
    assert rec['completed']==len(eligible)
    assert rec['late']==len(history)-len(eligible) and rec['late']<=1
    assert rec['best']==min(eligible,key=lambda i:history[i]['score'],default=None)
    assert times[0]/1e9==rec['first_s']


def check_search(n,m,rec):
    history=rec['history']
    if m=='DRL':
        assert len(history)==1 and history[0]['priority'] is None
        return
    seed=SEED+n*100
    assert rec['init_seed']==seed and rec['seed']==seed+METHODS.index(m)
    assert history[0]['priority']==initial(n,seed)
    # Re-create only the RNG choices from stored scores, without decoding.
    seen=iter(history)
    def consume(order):
        record=next(seen,None)
        if record is None:
            return None
        assert order==record['priority']
        return record['score'] if record['on_time'] else None
    stats=search(m,n,random.Random(rec['seed']),seed,consume)
    assert next(seen,None) is None and stats==rec['stats']
    if m=='GA':
        assert stats['offspring']==max(0,rec['completed']-POP)
        assert stats['generations']==stats['offspring']//(POP-1)
    else:
        assert stats['proposals']==max(0,rec['completed']-1)


def audit():
    ix=verify_inputs()
    summary=[]
    total=late=0
    max_err=0.
    ready=True
    fingerprints=set()
    tests=set()
    for n in CAP:
        folder=OUTPUT/f'n{n}'
        meta=read(folder/'manifest.json')
        parity=read(folder/'parity.json')
        done=read(folder/'done.json')
        cfg=config(n)
        assert meta['inputs']==ix and meta['code']==sha(HERE/'pilot.py')
        assert meta['model']==cfg['model']['sha256'] and meta['cap']==CAP[n]
        assert meta['threads']==1 and sorted(meta['order'])==sorted(METHODS)
        assert parity['identical_masks'] and parity['identical_actions']
        assert done['shared_start'] and done['no_insertion'] and done['parity']
        ready=ready and done['adequate_functional_test']
        rows=dataset(n)
        tests.update(r['scenario'] for r in rows[:-1])
        row=rows[-1]
        assert meta['sample_i']==row['i']==-1
        assert meta['scenario']==row['scenario'] and meta['sample_seed']==row['data_seed']
        fingerprints.add(row['scenario'])
        p=cfg['profile']
        engine=RouteEngine(row['sample'],cfg['config'],p,vehicles=p['num_vehicles'])
        first=[]
        for m in METHODS:
            rec=read(folder/f'{m}.json')
            assert rec['method']==m and rec['n']==n and rec['scenario']==row['scenario'] and rec['pilot_only']
            check_deadline(rec)
            check_search(n,m,rec)
            plans=set()
            hist=rec['history']
            for item in hist:
                total+=1
                late+=int(not item['on_time'])
                act=item['actions']
                a=replay(row['sample'],act,n,p)
                assert a==item['audit']
                independent=engine.cost(split_actions(act,n))
                assert independent and independent['completed']==a['total']
                assert abs(a['objective']-independent['objective'])<1e-5
                err=abs(item['score']-a['objective'])
                assert err<.02
                max_err=max(max_err,err)
                if item['on_time']:
                    plans.add(a['plan_sha'])
                if m!='DRL':
                    assert sorted(item['priority'])==list(range(3*n+len(token_ids(n)[0])))
            if m=='DRL':
                assert hist[0]['audit']['plan_sha']==parity['plan_sha']
                assert hist[0]['search_nodes']==parity['calls']
                assert hist[0]['score']==parity['score']
            else:
                first.append((hist[0]['priority'],hist[0]['actions'],hist[0]['score']))
            stats=rec['stats']
            best=hist[rec['best']] if rec['best'] is not None else None
            summary.append(dict(n=n,method=m,sample_index=-1,pilot_only=True,cap_s=CAP[n],
                first_s=rec['first_s'],elapsed_s=rec['elapsed_s'],overrun_s=max(0.,rec['elapsed_s']-CAP[n]),
                eligible=rec['completed'],unique_plans=len(plans),excluded_late=rec['late'],
                generations=stats.get('generations','') if m=='GA' else '',
                moves=stats.get('proposals','') if m=='SA' else '',
                accepted=stats.get('accepted','') if m=='SA' else '',
                accepted_cost_change=stats.get('changed','') if m=='SA' else '',
                best_submit_s=best['submit_ns']/1e9 if best else '',served=best['audit']['total'] if best else '',
                objective=best['score'] if best else '',scenario=row['scenario']))
        assert first[0]==first[1]
    assert len(fingerprints)==4 and len(tests)==800 and not fingerprints.intersection(tests)
    with (OUTPUT/'timing.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    result=dict(pilot_only=True,formal_runs=0,held_out=4,formal_overlap=0,checked=total,
                excluded_late=late,eligible=total-late,max_abs_objective_error=max_err,
                parity=True,functional_search_exercised=ready,source=sha(HERE/'pilot.py'),
                file_hashes={str(p.relative_to(OUTPUT)):sha(p) for p in sorted(OUTPUT.glob('n*/*.json'))})
    write(OUTPUT/'verification.json',result)
    print({k:v for k,v in result.items() if k!='file_hashes'})


if __name__=='__main__':
    audit()
