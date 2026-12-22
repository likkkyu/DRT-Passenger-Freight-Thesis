"""Resource-aware 7200-second pilot and 80-case formal queue, one worker per scale."""
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
os.chdir(ROOT)
CG=Path('/sys/fs/cgroup')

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
    assert all(sha(ROOT/k)==h for k,h in plan['source'].items())
    assert all(sha(HERE/k)==h for k,h in plan['files'].items())
    assert plan['solver_seconds']==7200 and plan['formal_per_size']==20 and plan['max_workers']==4
    assert plan['formal_batch']==read(ROOT/'outputs/wtc_autodl_20261221/manifest.json')['mac_id']
    assert (ROOT/'scip_1221/PAUSE').exists() and (ROOT/'scip_time_1221/PAUSE').exists()
    for name in ['scip_1221','scip_time_1221','scip_strengthened_1221','scip_priority_1221','scip_tightened_1221','scip_compact_1221']:
        assert not read(ROOT/name/'status.json')['active']
    jobs={}
    counts={'development':0,'formal':0}
    meta=dict(pid=os.getpid(),started=now(),plan=sid,target_development=4,target_formal=80)
    def usage():
        mem=int((CG/'memory.current').read_text())/2**30
        disk=shutil.disk_usage(HERE).free/2**30
        return mem,disk
    def status(state,phase,reason=None):
        mem,disk=usage()
        meta.update(state=state,phase=phase,reason=reason,updated=now(),
                    completed=counts,active={p.pid:{'n':n,'i':i} for p,(n,i) in jobs.items()},
                    memory_gib=round(mem,2),disk_gib=round(disk,2))
        save(HERE/'status.json',meta)

    for phase,amount in [('development',1),('formal',20)]:
        pending={n:list(range(amount)) for n in plan['sizes']}
        failure=None
        def validate(n,i):
            file=HERE/phase/f'{n}_{i:03d}.json'
            rec=read(file)
            assert (rec['plan'],rec['phase'],rec['n'],rec['i'],rec['cap_s'])==(sid,phase,n,i,7200)
            assert rec['solver_seconds_configured']==7200 and rec['threads']==1
            assert rec['status'] in ('optimal','timelimit','gaplimit','memlimit')
            if phase=='development' and rec['status']=='memlimit':
                raise ValueError(f'Scale {n} development memory limit; review before formal dispatch')
            assert rec['trace'] and 'audit' in rec['trace'][-1]
            counts[phase]+=1
        while any(pending.values()) or jobs:
            for proc,(n,i) in list(jobs.items()):
                if proc.poll() is None:
                    continue
                del jobs[proc]
                if proc.returncode:
                    failure=f'{phase} {n}/{i}: process exit {proc.returncode}'
                    continue
                try:
                    validate(n,i)
                except Exception as e:
                    failure=str(e)
            mem,disk=usage()
            stop=(HERE/'PAUSE').exists()
            if failure or stop or mem>=54 or disk<3:
                reason=failure or ('operator pause' if stop else 'resource threshold')
                status('draining',phase,reason)
                if not jobs:
                    status('failed' if failure else 'paused',phase,reason)
                    return
            else:
                busy={n for n,i in jobs.values()}
                # One task for each scale: the 200-order peak cannot multiply by four.
                for n in plan['sizes']:
                    if n in busy:
                        continue
                    while pending[n]:
                        i=pending[n].pop(0)
                        file=HERE/phase/f'{n}_{i:03d}.json'
                        if file.exists():
                            validate(n,i)
                            continue
                        with (HERE/f'{phase}.log').open('a') as log:
                            proc=subprocess.Popen(['nice','-n','15',sys.executable,'-Bu',str(HERE/'solve.py'),
                                                   str(n),str(i),phase],stdout=log,stderr=subprocess.STDOUT,
                                                  pass_fds=(lock.fileno(),))
                        jobs[proc]=(n,i)
                        break
                status('running',phase)
            if jobs:
                time.sleep(5)
    status('complete','formal')

if __name__=='__main__':
    main()
