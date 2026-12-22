"""Run paired service-first prototypes after the first model pilot releases CPUs."""
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path
from launch import read,sha,save,now

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
os.chdir(ROOT)

def main():
    lock=(HERE/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan=read(HERE/'plan.json')
    sid=sha(HERE/'plan.json')
    assert all(sha(ROOT/k)==v for k,v in plan['source'].items())
    assert all(sha(HERE/k)==v for k,v in plan['files'].items())
    for prior in ('scip_1221','scip_time_1221'):
        assert (ROOT/prior/'PAUSE').exists() and not read(ROOT/prior/'status.json')['active']
    meta=dict(pid=os.getpid(),plan=sid,target=4,started=now())
    jobs={}
    completed=0
    def status(state):
        meta.update(state=state,updated=now(),completed=completed,active={p.pid:key for p,key in jobs.items()})
        save(HERE/'status.json',meta)
    while read(ROOT/'scip_strengthened_1221/status.json')['state']!='complete':
        if (HERE/'PAUSE').exists() or read(ROOT/'scip_strengthened_1221/status.json')['state'] in ('failed','paused'):
            status('paused')
            return
        status('waiting')
        time.sleep(3)
    if (HERE/'PAUSE').exists():
        status('paused')
        return
    for n in [25,50]:
        for mode in ('common','no_route'):
            key=f'{n}_0_{mode}_priority'
            assert not (HERE/'raw'/(key+'.json')).exists()
            with (HERE/'runs.log').open('a') as log:
                proc=subprocess.Popen(['nice','-n','15',sys.executable,'-Bu',str(HERE/'service_priority.py'),
                                       str(n),'0',mode],stdout=log,stderr=subprocess.STDOUT,pass_fds=(lock.fileno(),))
            jobs[proc]=key
    failed=False
    while jobs:
        for proc,key in list(jobs.items()):
            if proc.poll() is None:
                continue
            del jobs[proc]
            if proc.returncode:
                failed=True
            else:
                assert read(HERE/'raw'/(key+'.json'))['plan']==sid
                completed+=1
        status('running')
        if jobs:
            time.sleep(3)
    status('failed' if failed else 'complete')

if __name__=='__main__':
    main()
