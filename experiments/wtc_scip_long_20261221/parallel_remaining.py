"""Schedule the unstarted SCIP cases without changing the frozen solve program."""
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CG = Path('/sys/fs/cgroup')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(value, allow_nan=False) + '\n')
    os.replace(tmp, path)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def usage():
    return (int((CG/'memory.current').read_text())/2**30,
            shutil.disk_usage(HERE).free/2**30)


def main():
    os.chdir(ROOT)
    plan = read(HERE/'plan.json')
    sid = sha(HERE/'plan.json')
    dispatch = read(HERE/'parallel_plan.json')
    assert dispatch['original_plan_sha'] == sid
    assert dispatch['controller_sha'] == sha(Path(__file__))
    assert plan['solver_seconds'] == 7200 and plan['threads'] == 1 and plan['formal_per_size'] == 20
    assert all(sha(ROOT/name) == digest for name,digest in plan['source'].items())
    assert all(sha(HERE/name) == digest for name,digest in plan['files'].items())
    assert int((CG/'memory.max').read_text()) >= 60*2**30
    quota, period = map(int, (CG/'cpu.max').read_text().split())
    assert quota/period >= dispatch['max_workers']
    assert (HERE/'PAUSE').exists(), 'original scheduler must be paused at run boundaries'
    assert dispatch['max_workers'] == 12
    scales = (25, 50, 100, 200)
    remaining_scales = (25, 50, 100)
    jobs = {}
    failed = {}
    started = now()
    def validate(n, i, phase):
        f=HERE/phase/f'{n}_{i:03d}.json'
        r=read(f)
        assert (r['plan'],r['phase'],r['n'],r['i'],r['cap_s']) == (sid,phase,n,i,7200)
        assert r['solver_seconds_configured']==7200 and r['threads']==1 and r['seed']==plan['seed']
        assert r['status'] in ('optimal','timelimit','gaplimit','memlimit')
        assert r['trace'] and 'audit' in r['trace'][-1]
    for n in scales:
        validate(n,0,'development')
    expected = {(n,i) for n in scales for i in range(20)}
    validated = set()

    def check_completed():
        for n,i in expected - validated:
            if (HERE/'formal'/f'{n}_{i:03d}.json').exists():
                validate(n,i,'formal')
                validated.add((n,i))
        return validated

    def original_active():
        s=read(HERE/'status.json')
        assert s['plan']==sid and s['state'] in ('draining','paused','complete'), s
        return {int(pid):(x['n'],x['i']) for pid,x in s['active'].items()
                if Path(f'/proc/{pid}').exists()}

    def publish(state, original, reason=None):
        mem,disk=usage()
        active={str(p.pid):{'n':n,'i':i,'queue':'parallel'} for p,(n,i) in jobs.items()}
        active.update({str(p):{'n':n,'i':i,'queue':'original'} for p,(n,i) in original.items()})
        save(HERE/'parallel_status.json',dict(state=state,pid=os.getpid(),started=started,
             updated=now(),plan=sid,dispatch_sha=sha(HERE/'parallel_plan.json'),target_formal=80,
             completed={'development':4,'formal':len(validated)},
             by_size={str(n):sum(a==n for a,b in validated) for n in scales},
             active=active,max_workers=dispatch['max_workers'],memory_gib=round(mem,2),
             disk_gib=round(disk,2),failures={f'{n}/{i}':str(x) for (n,i),x in failed.items()},reason=reason))

    with (HERE/'parallel.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # Do not dispatch while the original process could start another case.
        while read(HERE/'status.json')['state']=='running':
            time.sleep(2)
        check_completed()
        assert all((200,i) in validated for i in range(20))
        while True:
            original = original_active()
            for proc,case in list(jobs.items()):
                code=proc.poll()
                if code is None: continue
                del jobs[proc]
                if code:
                    failed[case]=code
                else:
                    try:
                        validate(*case,'formal')
                    except Exception as exc:
                        failed[case]=repr(exc)
            check_completed()
            active_cases=set(jobs.values())|set(original.values())
            assert len(active_cases)==len(jobs)+len(original)
            if validated==expected and not jobs and not original:
                publish('complete',original)
                return
            if (HERE/'PAUSE_PARALLEL').exists() or failed:
                reason='operator pause' if not failed else 'worker failure; drain active runs'
                publish('draining',original,reason)
                if not jobs and not original:
                    publish('failed' if failed else 'paused',original,reason)
                    return
                time.sleep(5)
                continue
            mem,disk=usage()
            # Estimate an upper envelope using historical RSS plus margin.
            # Memory reservations include the active legacy processes.
            reserved=sum(dispatch['reserve_gib'][str(n)] for n,i in active_cases)
            reserve_with_base=reserved + dispatch['container_baseline_gib']
            if mem < dispatch['memory_stop_gib'] and disk >= 3:
                for n in remaining_scales:
                    while len(active_cases)<dispatch['max_workers'] and sum(a==n for a,b in active_cases)<dispatch['max_per_scale']:
                        eligible=[(n,i) for i in range(20) if (n,i) not in validated and (n,i) not in active_cases and (n,i) not in failed]
                        if not eligible:break
                        cost=dispatch['reserve_gib'][str(n)]
                        if max(mem,reserve_with_base)+cost > dispatch['memory_stop_gib']:
                            break
                        case=eligible[0]
                        with (HERE/'formal_parallel.log').open('a') as log:
                            proc=subprocess.Popen(['nice','-n','15',sys.executable,'-Bu',str(HERE/'solve.py'),str(case[0]),str(case[1]),'formal'],
                                                  stdout=log,stderr=subprocess.STDOUT,pass_fds=(lock.fileno(),))
                        jobs[proc]=case
                        active_cases.add(case)
                        reserve_with_base+=cost
            publish('running',original)
            time.sleep(5)


if __name__=='__main__':
    main()
