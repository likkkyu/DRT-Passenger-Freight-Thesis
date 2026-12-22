"""One local queue with atomic run checkpoints and a reproducible, sealed plan."""
from collections import Counter
import fcntl
from importlib.metadata import version
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback

import psutil

from experiment import (CAL, DEST, HERE, ROOT, THREADS, SIZES, POPULATION, dataset, read, write,
                        sha, stamp, source_hashes, verify_inputs, pilot, seeds, METHODS)
from formal_worker import check_files, indices, order, ORDER_SEED, REPEATS

LOCK=DEST/'queue.lock'
PAUSE=DEST/'PAUSE'
STATUS=DEST/'status.json'
MANIFEST=DEST/'manifest.json'
LOG=DEST/'run.log'
TARGET=len(SIZES)*200*(1+2*REPEATS)


def plan():
    budget=read(CAL/'budgets.json')
    cal=read(CAL/'manifest.json')
    ix=verify_inputs()
    assert cal['inputs']==ix and cal['sources']==source_hashes()
    assert budget['calibration']==sha(CAL/'manifest.json') and budget['script']==sha(HERE/'budget.py')
    assert budget['paired_initials']==16 and budget['formal_overlap']==0
    assert len(budget['records'])==48 and all(sha(CAL/k)==h for k,h in budget['records'].items())
    assert all(sha(CAL/f'data_{n}.json')==cal['files'][str(n)] for n in SIZES)
    known=set(cal['warm'].values())
    known.update(x['scenario'] for n in SIZES for x in read(CAL/f'data_{n}.json'))
    assert len(known)==20
    keys=set()
    for n in SIZES:
        assert sorted(i for w in range(THREADS) for i in indices(n,w))==list(range(200))
        for row in dataset(n):
            assert row['scenario'] not in known
            known.add(row['scenario'])
            i=row['i']
            if i==-1:
                continue
            assert sorted(order(n,i))==sorted([('DRL',0)]+[(m,r) for r in range(REPEATS) for m in ('GA','SA')])
            for r in range(REPEATS):
                init,a=seeds(n,i,r,'GA',False)
                shared,b=seeds(n,i,r,'SA',False)
                assert shared==init
                keys.update([init,a,b])
    assert len(known)==824 and len(keys)==800*REPEATS*3
    code=source_hashes()
    for name in ('budget.py','formal_worker.py','formal_queue.py','formal_report.py'):
        code[str((HERE/name).relative_to(ROOT))]=sha(HERE/name)
    result=dict(inputs=ix,code=code,budget_sha=sha(CAL/'budgets.json'),budgets_s=budget['budgets_s'],
                population=POPULATION,elite=1,mutation=pilot.MUTATION,temperature=pilot.T0,
                cooling=pilot.COOLING,workers=THREADS,threads_per_worker=1,repeats=REPEATS,
                order_seed=ORDER_SEED,sizes=list(SIZES),scenarios_per_size=200,target=TARGET,
                methods=list(METHODS),drl='one greedy full decode, pretrained',score='minimum get_costs',
                endpoints=[.25,.5,1.],aggregate='average repeats per case, then average cases',
                clock='wall time per call, include tensorization and initialization, exclude late candidates',
                python=sys.version,system=platform.system(),arch=platform.machine(),
                torch=version('torch'),numpy=version('numpy'))
    check_files(result)
    return result


def progress():
    counts={str(n):dict(Counter(p.stem.split('_')[1] for p in (DEST/'raw'/str(n)).glob('*_*_*.json')))
            for n in SIZES}
    workers=[read(p) for p in sorted((DEST/'workers').glob('*.json'))]
    return dict(updated=stamp(),runs=sum(sum(c.values()) for c in counts.values()),target=TARGET,
                by_size=counts,workers=workers,errors=len(list((DEST/'errors').glob('*.json'))),
                disk_gib=round(shutil.disk_usage(DEST).free/2**30,2),
                available_gib=round(psutil.virtual_memory().available/2**30,2))


def pause(reason):
    try:
        with PAUSE.open('x',encoding='utf-8') as out:
            print(stamp(),reason,file=out)
    except FileExistsError:
        pass


def refresh(info):
    curr=progress()
    if curr['disk_gib']<1.5 or curr['available_gib']<.5:
        pause('resource limit')
    if PAUSE.exists():
        info.update(state='pausing',reason=PAUSE.read_text().strip())
    write(STATUS,dict(info,**curr))


def run(lock):
    info=dict(started=stamp(),pid=os.getpid(),state='checking')
    workers=[]
    try:
        print(stamp(),'checking launch',os.getpid(),flush=True)
        refresh(info)
        current=plan()
        if MANIFEST.exists():
            assert read(MANIFEST)==current,'Environment or protocol changed'
        else:
            assert progress()['runs']==0
            write(MANIFEST,current)
        info.update(run_id=sha(MANIFEST),budgets_s=current['budgets_s'])
        if shutil.which('caffeinate'):
            power=subprocess.Popen(['caffeinate','-s','-w',str(os.getpid())])
            info['ac_awake_pid']=power.pid
        for n in SIZES:
            info.update(n=n,state='running')
            refresh(info)
            if PAUSE.exists():
                info['state']='paused'
                return 0
            print(stamp(),'start',n,flush=True)
            for shard in range(THREADS):
                workers.append(subprocess.Popen([sys.executable,'-B','-u',str(HERE/'formal_worker.py'),
                        str(n),str(shard)],pass_fds=(lock.fileno(),)))
            info['pids']=[p.pid for p in workers]
            while True:
                refresh(info)
                codes=[p.poll() for p in workers]
                if any(x not in (None,0) for x in codes):
                    raise RuntimeError(f'worker failure {codes}')
                if None not in codes:
                    break
                time.sleep(10)
            workers.clear()
            info.pop('pids')
            if PAUSE.exists():
                info['state']='paused'
                return 0
            assert progress()['by_size'][str(n)]==dict(DRL=200,GA=200*REPEATS,SA=200*REPEATS)
            info.update(state='auditing')
            refresh(info)
            subprocess.run([sys.executable,'-B','-u',str(HERE/'formal_report.py')],check=True)
            summary=read(DEST/'summary/status.json')
            assert summary['state'] in ('complete','partial') and not summary['requires_review']
        assert progress()['runs']==TARGET and summary['complete']
        info['state']='complete'
        return 0
    except BaseException:
        info.update(state='review',reason=traceback.format_exc())
        for proc in workers:
            if proc.poll() is None:
                proc.terminate()
        for proc in workers:
            proc.wait()
        raise
    finally:
        write(STATUS,dict(info,**progress()))
        print(stamp(),info['state'],flush=True)


def main():
    mode=sys.argv[1] if len(sys.argv)==2 else ''
    if mode not in ('start','resume','run','pause','status'):
        raise SystemExit('formal_queue.py start|status|pause|resume|run')
    DEST.mkdir(exist_ok=True,parents=True)
    if mode=='pause':
        pause('manual')
        print('Pause requested. Workers finish their current calls first.')
        return 0
    with LOCK.open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            busy=False
        except BlockingIOError:
            busy=True
        if mode=='status':
            print(json.dumps(dict(locked=busy,last=read(STATUS) if STATUS.exists() else None,
                                  live=progress()),ensure_ascii=False,indent=2))
            return 0
        if busy:
            raise SystemExit('Queue already running')
        if PAUSE.exists():
            if mode!='resume':
                raise SystemExit('Paused. Use resume.')
            os.replace(PAUSE,DEST/f'pause_{time.time_ns()}.txt')
        if mode=='run':
            return run(lock)
    with LOG.open('ab') as log:
        proc=subprocess.Popen([sys.executable,'-B','-u',str(HERE/'formal_queue.py'),'run'],
                 start_new_session=True,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        try:
            return proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            print('PID',proc.pid,'log',LOG,flush=True)
            return 0


if __name__=='__main__':
    sys.exit(main())
