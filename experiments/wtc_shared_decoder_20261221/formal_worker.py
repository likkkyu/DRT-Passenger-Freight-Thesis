"""A single CPU shard, with per-run validation and independent scenario assignment."""
import os
import random
import sys
import time
import traceback
from experiment import (CAL,DEST,HERE,ROOT,THREADS,SIZES,inputs,setup,warmup,dataset,read,write,
                        sha,solve,stamp,source_hashes,POPULATION)
from budget import validate, pair

REPEATS=5
ORDER_SEED=635211


def order(n,i):
    rng=random.Random(ORDER_SEED+10000*n+i)
    for r in range(REPEATS):
        methods=['GA','SA']
        if r==0:
            methods.append('DRL')
        rng.shuffle(methods)
        for method in methods:
            yield method,r


def indices(n,shard):
    permutation=list(range(200))
    random.Random(ORDER_SEED+n).shuffle(permutation)
    return permutation[shard::THREADS]


def check_files(plan):
    assert plan['code'].items()>=source_hashes().items()
    assert all(sha(ROOT/name)==h for name,h in plan['code'].items())
    assert plan['population']==POPULATION and plan['repeats']==REPEATS
    assert plan['order_seed']==ORDER_SEED and plan['workers']==THREADS
    assert plan['budget_sha']==sha(CAL/'budgets.json')
    assert plan['budgets_s']==read(CAL/'budgets.json')['budgets_s']
    assert read(CAL/'budgets.json')['calibration']==sha(CAL/'manifest.json')


def recpath(n,i,m,r):
    return DEST/'raw'/str(n)/f'{i:03d}_{m}_{r}.json'


def work(n,shard):
    assert n in SIZES and 0<=shard<THREADS
    run_id=sha(DEST/'manifest.json')
    plan=read(DEST/'manifest.json')
    check_files(plan)
    cap=plan['budgets_s'][str(n)]
    progress=DEST/'workers'/f'{shard}.json'
    info=dict(n=n,shard=shard,pid=os.getpid(),state='warming',started=stamp())
    write(progress,info)
    rec=None
    try:
        drl,ix=inputs()
        assert ix==plan['inputs']
        model,profile,kw=setup(drl,n)
        rows=dataset(n)
        with drl.torch.no_grad():
            assert warmup(drl,model,profile,kw,n)==read(CAL/'manifest.json')['warm'][str(n)]
            for i in indices(n,shard):
                row=rows[i]
                paired={}
                for m,r in order(n,i):
                    rec=None
                    if (DEST/'PAUSE').exists():
                        write(progress,dict(info,state='paused',updated=stamp()))
                        return
                    path=recpath(n,i,m,r)
                    info.update(i=i,method=m,repeat=r,state='running',started=stamp(),cap_s=cap)
                    is_new=not path.exists()
                    if is_new:
                        write(progress,info)
                        rec=solve(drl,model if m=='DRL' else None,profile,kw,row,m,r,cap,run_id,False)
                    else:
                        rec=read(path)
                    validate(row,rec,m,r,cap,run_id,False,profile)
                    if m!='DRL':
                        paired[m,r]=rec
                        if ('GA',r) in paired and ('SA',r) in paired:
                            pair(paired['GA',r],paired['SA',r])
                    if is_new:
                        write(path,rec)
                        print(stamp(),n,i,m,r,'eligible',rec['completed'],'unique',rec['unique'],
                              'elapsed',round(rec['elapsed_s'],3),'no_submit',rec['no_submit'],flush=True)
                    rec=None
                assert sha(DEST/'manifest.json')==run_id
                check_files(plan)
        write(progress,dict(info,state='done',updated=stamp()))
    except Exception:
        exc=dict(info,state='error',updated=stamp(),traceback=traceback.format_exc())
        write(DEST/'errors'/f'{time.time_ns()}_{shard}.json',dict(exc,unvalidated=rec))
        write(progress,exc)
        raise


if __name__=='__main__':
    work(int(sys.argv[1]),int(sys.argv[2]))
