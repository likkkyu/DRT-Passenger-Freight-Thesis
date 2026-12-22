"""Paired pilot queue. Never restarts or alters prior SCIP work."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import datetime

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
os.chdir(ROOT)

def read(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path,value):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,allow_nan=False)+'\n')
    os.replace(tmp,path)

def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')

def main():
    lock=(HERE/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan=read(HERE/'plan.json')
    sid=sha(HERE/'plan.json')
    assert all(sha(ROOT/k)==v for k,v in plan['source'].items())
    assert all(sha(HERE/k)==v for k,v in plan['files'].items())
    assert plan['workers']==4 and plan['sizes']==[25,50] and plan['cases']==[0]
    for prior in ('scip_1221','scip_time_1221'):
        assert (ROOT/prior/'PAUSE').exists() and not read(ROOT/prior/'status.json')['active']
    # All four model/start variants run side-by-side on the same development case.
    pending=[(n,i,mode,variant) for n in plan['sizes'] for i in plan['cases']
             for mode in plan['methods'] for variant in plan['variants']]
    completed=0
    jobs={}
    meta=dict(pid=os.getpid(),started=now(),target=len(pending),plan=sid)
    def status(state):
        mem=int(Path('/sys/fs/cgroup/memory.current').read_text())/2**30
        meta.update(state=state,updated=now(),completed=completed,
                    active={proc.pid:key for proc,key in jobs.items()},memory_gib=mem)
        save(HERE/'status.json',meta)
    failed=False
    while pending or jobs:
        for proc,key in list(jobs.items()):
            if proc.poll() is None:
                continue
            del jobs[proc]
            if proc.returncode:
                failed=True
                continue
            data=read(HERE/'raw'/(key+'.json'))
            assert data['plan']==sid and not data['test']
            completed+=1
        stopped=(HERE/'PAUSE').exists()
        memory=int(Path('/sys/fs/cgroup/memory.current').read_text())/2**30
        if failed or stopped or memory>=52:
            status('draining')
            if not jobs:
                status('failed' if failed else 'paused')
                return
        else:
            while len(jobs)<4 and pending:
                n,i,mode,variant=pending.pop(0)
                key=f'{n}_{i}_{mode}_{variant}'
                file=HERE/'raw'/(key+'.json')
                if file.exists():
                    assert read(file)['plan']==sid
                    completed+=1
                    continue
                with (HERE/'runs.log').open('a') as log:
                    proc=subprocess.Popen(['nice','-n','15',sys.executable,'-Bu',str(HERE/'benchmark.py'),
                                           str(n),str(i),mode,'run',variant],stdout=log,
                                          stderr=subprocess.STDOUT,pass_fds=(lock.fileno(),))
                    jobs[proc]=key
            status('running')
        if jobs:
            time.sleep(3)
    status('complete')

if __name__=='__main__':
    main()
