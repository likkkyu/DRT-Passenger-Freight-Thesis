"""Resource-aware standalone SCIP supervision. Never alters the other queue."""
import fcntl,os,sys,subprocess,time,json,hashlib,datetime,shutil,traceback,gzip
from pathlib import Path
import psutil
D=Path(__file__).resolve().parent
ROOT=D.parent
os.chdir(ROOT)
primary=ROOT/'outputs/wtc_autodl_20261221'
cg=Path('/sys/fs/cgroup')
limits={25:4,50:4,100:4,200:2}
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,r):
    tmp=D/(name+'.tmp')
    tmp.write_text(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n')
    os.replace(tmp,D/name)
def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def usage():
    mem=int((cg/'memory.current').read_text())/2**30
    cpu=dict(line.split() for line in (cg/'cpu.stat').read_text().splitlines())
    return mem, int(cpu['nr_throttled']),shutil.disk_usage(D).free/2**30
def main():
    lock=(D/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    spec=read(D/'spec.json')
    assert spec['batch']==read(primary/'manifest.json')['mac_id']
    assert spec['budgets']==read(primary/'manifest.json')['budgets_s']
    assert spec['cases']==100 and spec['seed']==1234
    jobs={}
    meta=dict(pid=os.getpid(),started=now(),target=400,state='checking')
    seen=0
    code=sha(D/'solve_one.py')
    sid=sha(D/'spec.json')
    def update(state):
        mem,throttled,disk=usage()
        meta.update(state=state,updated=now(),completed=seen,active={p.pid:i for p,i in jobs.items()},
                    memory_gib=round(mem,3),disk_gib=round(disk,3),throttled=throttled)
        save('status.json',meta)
    try:
        assert all(sha(ROOT/k)==h for k,h in spec['sources'].items())
        assert all(sha(D/k)==h for k,h in spec['files'].items())
        plan=dict(code=code,spec_hash=sid,limits=limits,launcher=sha(Path(__file__)),budget=spec['budgets'],
                  initial='GA and SA repeat zero, one charged common decode',seed=1234,threads=1,
                  cases='0..99 per size',origin='AutoDL CPU',batch=spec['batch'])
        if (D/'manifest.json').exists():assert read(D/'manifest.json')==json.loads(json.dumps(plan))
        else:save('manifest.json',plan)
        for n in limits:
            t=read(D/f'test/{n}/000.json')
            assert t['test'] and t['spec_hash']==sid and t['code_hash']==code
            assert t['solver']['warm_start_added'] and not t['late'] and abs(t['tensor']-t['audit']['objective'])<.02
        prev=usage()[1]
        for n,workers in limits.items():
            meta['n']=n
            with gzip.open(D/f's{n}.gz','rt') as f:rows=json.load(f)['formal']
            pending=[]
            def verify(i):
                rec=read(D/f'raw/{n}/{i:03d}.json')
                assert (rec['i'],rec['n'],rec['test'],rec['code_hash'],rec['spec_hash'])==(i,n,False,code,sid)
                assert rec['scenario']==rows[i]['scenario'] and rec['cap_s']==spec['budgets'][str(n)]
                assert abs(rec['tensor']-rec['audit']['objective'])<.02
            for i in range(100):
                if (D/f'raw/{n}/{i:03d}.json').exists():
                    verify(i);seen+=1
                else:pending.append(i)
            while jobs or pending:
                for p,i in list(jobs.items()):
                    if p.poll() is not None:
                        del jobs[p]
                        if p.returncode:raise RuntimeError((n,i,p.returncode))
                        verify(i);seen+=1
                mem,throttle,disk=usage()
                if mem>53 or disk<2 or throttle-prev>20:raise RuntimeError(('resource stop',mem,throttle-prev,disk))
                if (D/'PAUSE').exists():
                    update('pausing' if jobs else 'paused')
                    if not jobs:return
                else:
                    while pending and len(jobs)<workers and mem<44:
                        assert sha(D/'solve_one.py')==code and sha(D/'spec.json')==sid
                        i=pending.pop(0)
                        proc=subprocess.Popen(['nice','-n','15',sys.executable,'-Bu',str(D/'solve_one.py'),str(n),str(i),'formal'],
                                             pass_fds=(lock.fileno(),))
                        jobs[proc]=i
                    update('running' if jobs or not pending else 'waiting for memory')
                if jobs or pending:time.sleep(3)
        assert seen==400
        update('complete')
    except BaseException:
        for p in jobs:
            if p.poll() is None:p.terminate()
        for p in jobs:p.wait()
        jobs.clear()
        meta['reason']=traceback.format_exc()
        update('review')
        raise
if __name__=='__main__':main()
