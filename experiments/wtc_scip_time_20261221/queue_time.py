"""Resource-aware standalone SCIP supervision. Never alters the other queue."""
import fcntl,os,sys,subprocess,time,json,hashlib,datetime,shutil,traceback,gzip
from pathlib import Path
import psutil
D=Path(__file__).resolve().parent
ROOT=D.parent
os.chdir(ROOT)
primary=ROOT/'outputs/wtc_autodl_20261221'
cg=Path('/sys/fs/cgroup')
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
    spec=read(D/'plan.json')
    sid=sha(D/'plan.json')
    assert __debug__ and spec['old_batch']==read(primary/'manifest.json')['mac_id']
    assert all(sha(ROOT/k)==h for k,h in spec['source'].items())
    assert all(sha(D/k)==h for k,h in spec['files'].items())
    assert spec['sizes']==[25,50] and spec['workers']==4 and spec['methods']==['common','no_route']
    jobs={}
    meta=dict(pid=os.getpid(),started=now(),target=16,plan=sid,completed=0)
    def update(state):
        mem,th,disk=usage()
        meta.update(state=state,updated=now(),active={p.pid:key for p,key in jobs.items()},
                    memory_gib=round(mem,2),disk_gib=round(disk,2),throttled=th)
        save('status.json',meta)
    def safe():
        mem,th,disk=usage()
        return ((ROOT/'scip_1221/PAUSE').exists() and read(ROOT/'scip_1221/status.json')['state']=='paused'
                and not (D/'PAUSE').exists() and mem<53 and disk>3)
    for test in (True,False):
        folder=D/('smoke' if test else 'raw')
        for n in ([None] if test else [25,50]):
            tasks=[(x,i,a) for x in ([25,50] if test else [n]) for i in range(1 if test else 4) for a in spec['methods']]
            def validate(key):
                data=read(folder/(key+'.json'))
                assert data['plan']==sid and data['test']==test
                assert key==f"{data['n']}_{data['i']}_{data['mode']}"
                assert set(map(int,data['marks']))==set([12,22] if test else spec['cutoffs'])
                if not test:meta['completed']+=1
            fail=False
            while jobs or tasks:
                for proc,key in list(jobs.items()):
                    if proc.poll() is not None:
                        del jobs[proc]
                        if proc.returncode:fail=True
                        else:validate(key)
                if fail or not safe():
                    update('draining')
                    if not jobs:
                        update('failed' if fail else 'paused')
                        return
                else:
                    while tasks and len(jobs)<4:
                        x,i,a=tasks.pop(0)
                        key=f'{x}_{i}_{a}'
                        if (folder/(key+'.json')).exists():
                            validate(key)
                            continue
                        with (D/('smoke.log' if test else 'runs.log')).open('a') as log:
                            proc=subprocess.Popen(['nice','-n','15',sys.executable,'-Bu',str(D/'timed.py'),str(x),str(i),a,'smoke' if test else 'run'],
                                stdout=log,stderr=subprocess.STDOUT,pass_fds=(lock.fileno(),))
                            jobs[proc]=key
                    update('smoke' if test else 'running')
                if jobs:time.sleep(3)
    assert meta['completed']==16
    update('complete')

if __name__=='__main__':main()
