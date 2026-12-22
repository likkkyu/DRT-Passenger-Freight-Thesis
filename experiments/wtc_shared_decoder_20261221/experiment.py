"""Shared, single-threaded execution for independent calibration and locked comparison."""
import datetime
import math
import os
import random
import sys
import time
import pilot
from pilot import (HERE, OUTPUT, METHODS, SIZES, ROOT, CHECKED, TIMING, config, dataset,
                   read, write, sha, replay, tensors, reset, decode, network, verify_inputs)
from protocol import digest, DATA, encode

# Only the population differs from the four-individual functional smoke test.
POPULATION=8
pilot.POP=POPULATION
DEV_COUNT=4
DEV_LIMIT={25:12,50:26,100:60,200:132}
CAL=OUTPUT/'calibration_paired'
DEST=OUTPUT/'formal'
THREADS=4
SEED_BASE=42612000


def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def source_hashes():
    return {str(path.relative_to(ROOT)):sha(path) for path in
            [HERE/'experiment.py',HERE/'pilot.py',CHECKED/'protocol.py',CHECKED/'worker.py']}


def inputs():
    ix=verify_inputs()
    import decoder as drl
    assert drl.torch.get_num_threads()==drl.torch.get_num_interop_threads()==1
    assert TIMING/'decoder.py'==pilot.Path(drl.__file__).resolve()
    assert 'compare' not in sys.modules and 'scip_selective' not in sys.modules
    return drl,ix


def fresh(drl,n,count,seed):
    ds=drl.MCVRPPDTWDataset(num_samples=count,graph_size=n,seed=seed)
    rows=[]
    for j in range(count):
        s=drl.ac.lists(ds[j])
        rows.append(dict(n=n,i=j,sample=s,scenario=digest(s),data_seed=seed,within_batch=j))
    return rows


def setup(drl,n):
    model,c,p,kw=drl.setup(n)
    cfg=config(n)
    assert c==cfg['config'] and p==cfg['profile'] and kw==cfg['kwargs']
    assert model.decode_type=='greedy' and not model.training and model._lazy_certificate_decoder_version==4
    assert drl.lazy.reference.MAX_SEARCH_NODES==2000 and (n+5)//6==p['num_vehicles']
    assert kw==dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,
                    enable_viability_fallback=False,relax_pickup_commitment_trip_time=False)
    return model,p,kw


def seeds(n,i,r,m,dev):
    shared=SEED_BASE+int(dev)*10000000+n*10000+i*40+r*4
    return shared,shared+METHODS.index(m)


def solve(drl,model,p,kw,row,m,r,cap,run_id,dev,one=False):
    n,i=row['n'],row['i']
    assert (model is not None)==(m=='DRL') and m in METHODS
    shared,seed=seeds(n,i,r,m,dev)
    assert digest(row['sample'])==row['scenario']
    history=[]
    started=stamp()
    best=None
    first_priority=None
    cpu=time.process_time_ns()
    start=time.perf_counter_ns()
    end=start+int(cap*1e9)
    inp=drl.default_collate([tensors(row['sample'])])
    rng=random.Random(seed)

    def candidate(order):
        nonlocal best,first_priority
        if (one and history) or time.perf_counter_ns()>=end:
            return None
        if not history and order is not None:
            first_priority=tuple(order)
        reset(drl)
        score,actions=(network(model,inp,kw) if m=='DRL' else decode(drl,inp,kw,n,order))
        assert math.isfinite(score)
        rec=dict(score=score,actions=actions,calls=drl.lazy.STATS['search_nodes'])
        previous=best
        if best is None or score<best['score']:
            best=rec
        history.append(rec)
        now=time.perf_counter_ns()
        rec['submit_ns']=now-start
        if now>end:
            best=previous
            return None
        return score

    if m=='DRL':
        candidate(None)
        stats={}
    else:
        stats=pilot.search(m,n,rng,shared,candidate)
    elapsed=(time.perf_counter_ns()-start)/1e9
    cpu_s=(time.process_time_ns()-cpu)/1e9
    assert drl.fingerprint({k:v[0] for k,v in inp.items()})==row['scenario']
    if m!='DRL' and history:
        assert first_priority==tuple(pilot.initial(n,shared))
    trace=[]
    reference=None
    unique=set()
    late=0
    max_diff=0.
    for h in history:
        audit=replay(row['sample'],h['actions'],n,p)
        err=abs(audit['objective']-h['score'])
        assert err<.02,(m,n,i,err)
        max_diff=max(err,max_diff)
        eligible=h['submit_ns']<=end-start
        if eligible:
            unique.add(audit['plan_sha'])
        else:
            late+=1
        if h is best:
            h['audit']=audit
        if m=='DRL' and 'reference' in row:
            ref=row['reference']
            reference=(ref['plan_sha']==audit['plan_sha'] and ref['calls']==h['calls']
                       and ref['total']==audit['total'])
        trace.append([h['submit_ns'],h['score'],audit['total'],audit['plan_sha'][:20]])
    assert late<=1 and best is min((h for h in history if h['submit_ns']<=end-start),
                                  default=None,key=lambda h:h['score'])
    return dict(run_id=run_id,n=n,i=i,method=m,repeat=r,scenario=row['scenario'],development=dev,
                cap_s=cap,started=started,pid=os.getpid(),elapsed_s=elapsed,cpu_s=cpu_s,
                init_seed=None if m=='DRL' else shared,seed=None if m=='DRL' else seed,
                init_sha=digest(first_priority) if first_priority is not None else None,
                trace=trace,best=best,completed=len(history)-late,late=late,
                unique=len(unique),stats=stats,reference_match=reference,
                max_score_gap=max_diff,no_submit=best is None)


def warmup(drl,model,p,kw,n):
    row=fresh(drl,n,1,33710000+n)[0]
    row['i']=-1
    for m in METHODS:
        rec=solve(drl,model if m=='DRL' else None,p,kw,row,m,0,3600,'warmup',True,one=True)
        assert rec['completed']==1
    return row['scenario']


def generate():
    drl,ix=inputs()
    assert not (CAL/'manifest.json').exists()
    pool={r['scenario'] for n in SIZES for r in dataset(n)}
    assert len(pool)==804
    hashes={}
    warm={}
    for n in SIZES:
        rows=fresh(drl,n,DEV_COUNT,33720000+n)
        warm[n]=fresh(drl,n,1,33710000+n)[0]['scenario']
        for ident in [warm[n]]+[r['scenario'] for r in rows]:
            assert ident not in pool
            pool.add(ident)
        path=CAL/f'data_{n}.json'
        write(path,rows)
        hashes[n]=sha(path)
    write(CAL/'manifest.json',dict(created=stamp(),inputs=ix,sources=source_hashes(),files=hashes,
          warm=warm,dev_count=DEV_COUNT,limits_s=DEV_LIMIT,workers=THREADS,pop=POPULATION,elite=1,
          mutation=pilot.MUTATION,temperature=pilot.T0,cooling=pilot.COOLING,formal_overlap=0,
          rule='Ceil to 5 s, max of 4x worst DRL, 92 x GA p75 seconds/candidate and 101 x SA p75 seconds/candidate. Per-instance whole elapsed / all completed evaluations including late. Linear interpolation.'))
    print('Disjoint: formal 800, previous warmup 4, new warmup 4, development',DEV_COUNT*4,flush=True)


def calibrate(j):
    drl,ix=inputs()
    plan=read(CAL/'manifest.json')
    assert plan['inputs']==ix and plan['sources']==source_hashes()
    assert 0<=j<DEV_COUNT
    for n in SIZES:
        file=CAL/f'data_{n}.json'
        assert sha(file)==plan['files'][str(n)]
        row=read(file)[j]
        model,p,kw=setup(drl,n)
        with drl.torch.no_grad():
            assert warmup(drl,model,p,kw,n)==plan['warm'][str(n)]
            methods=list(METHODS)
            random.Random(37370000+n*20+j).shuffle(methods)
            for m in methods:
                path=CAL/'raw'/str(n)/f'{j}_{m}.json'
                if path.exists():
                    assert read(path)['run_id']==sha(CAL/'manifest.json')
                    continue
                result=solve(drl,model if m=='DRL' else None,p,kw,row,m,0,DEV_LIMIT[n],
                             sha(CAL/'manifest.json'),True)
                write(path,result)
                print(stamp(),n,j,m,result['completed'],result['stats'],flush=True)
            a,b=[read(CAL/'raw'/str(n)/f'{j}_{x}.json') for x in ('GA','SA')]
            assert a['init_sha']==b['init_sha'] and a['trace'][0][1:]==b['trace'][0][1:]


if __name__=='__main__':
    if sys.argv[1:] == ['generate']:
        generate()
    elif len(sys.argv)==3 and sys.argv[1]=='calibrate':
        calibrate(int(sys.argv[2]))
    else:
        raise SystemExit('generate | calibrate SHARD')
