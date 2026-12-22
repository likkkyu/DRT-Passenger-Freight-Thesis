"""CPU launch and resume for four fixed checkpoints, GA, SA and SCIP."""
from protocol import *
import argparse
import fcntl
from importlib.metadata import version
import platform
import subprocess
import time
import psutil

def resources():
    mem=psutil.virtual_memory().total
    cpus=os.cpu_count() or 1
    if hasattr(os,'sched_getaffinity'):
        cpus=min(cpus,len(os.sched_getaffinity(0)))
    for fn in ('/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory/memory.limit_in_bytes'):
        if Path(fn).is_file():
            val=Path(fn).read_text().strip()
            if val.isdigit():
                mem=min(mem,int(val))
    limit=Path('/sys/fs/cgroup/cpu.max')
    if limit.is_file():
        quota,period=limit.read_text().split()
        if quota!='max':
            cpus=min(cpus,max(1,int(quota)//int(period)))
    return cpus,mem/2**30

def cpu_info():
    p=Path('/proc/cpuinfo')
    if p.exists():
        return next((s.split(':',1)[1].strip() for s in p.read_text().splitlines()
                     if s.startswith('model name') and ':' in s), platform.machine())
    if sys.platform=='darwin':
        r=subprocess.run(['sysctl','-n','machdep.cpu.brand_string'],capture_output=True,text=True)
        if r.returncode==0:
            return r.stdout.strip()
    return platform.machine()

def prepare(dest,smoke,scip_cases):
    ix=verify_inputs()
    cxx=os.getenv('CXX','c++')
    manifest=dict(archive=ix,smoke=smoke,scip_cases=scip_cases,os=platform.platform(),cpu=platform.machine(),cpu_info=cpu_info(),
        python=platform.python_version(),packages={k:version(k) for k in
        ('torch','numpy','scipy','scikit-learn','tqdm','pyscipopt','psutil')},
        sources={k:sha(HERE/k) for k in ('protocol.py','run.py','worker.py','report.py')},
        compiler=subprocess.check_output([cxx,'--version'],text=True).splitlines()[0],
        threads=1,ga_sa_seconds=BUDGET,scip_seconds=SCIP_SECONDS,scip_tolerance=SCIP_TOL,
        formal_repeats=REPEATS,bootstrap=BOOTSTRAPS)
    plan=dest/'manifest.json'
    so=dest/'insert.so'
    if plan.exists():
        manifest['library']=sha(so)
        if read(plan)!=json.loads(encode(manifest)):
            raise ValueError('Run environment or code changed. Use a new --out directory.')
    else:
        if (dest/'raw').exists():
            raise ValueError('Missing manifest for an existing run')
        subprocess.run([cxx,'-std=c++17','-O3','-fPIC','-dynamiclib' if sys.platform=='darwin' else '-shared',
                        str(SUPP/'ga_sa/insert.cpp'),'-o',str(so)],check=True)
        manifest['library']=sha(so)
        write(plan,manifest)

def run_workers(dest,n,phase,count,smoke):
    print(f'N={n}  {phase}  workers={count}',flush=True)
    workers=[]
    try:
        for j in range(count):
            cmd=[sys.executable,'-B',str(HERE/'worker.py'),str(dest),str(n),str(j),str(count),phase,
                 'check' if smoke else 'formal']
            workers.append(subprocess.Popen(cmd))
        while any(w.poll() is None for w in workers):
            if any(w.returncode for w in workers):
                break
            time.sleep(.5)
        if any(w.poll() for w in workers):
            raise RuntimeError('Worker failed. Inspect the log and errors directory. Rerun to resume.')
    finally:
        for w in workers:
            if w.poll() is None:
                w.terminate()
        for w in workers:
            w.wait()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','fast','scip','full','report'])
    parser.add_argument('--out',type=Path,default=ROOT/'outputs/wtc_four_checked_20261221')
    parser.add_argument('--workers',type=int,default=8,choices=range(1,101),metavar='1..100')
    parser.add_argument('--scip-cases',type=int,choices=(30,100,200),default=100)
    args=parser.parse_args()
    smoke=args.action=='check'
    dest=args.out.resolve()/('test' if smoke else 'formal')
    if args.action=='report':
        from report import report
        report(dest)
        return
    dest.mkdir(parents=True,exist_ok=True)
    cpus,mem=resources()
    print(f'{dest}  CPUs={cpus}  RAM={mem:.1f} GiB',flush=True)
    with (dest/'launch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action in ('full','scip') and mem<22:
            raise RuntimeError('Insufficient RAM for N200 SCIP with this configuration. Use fast for CPU inference only.')
        if smoke:
            subprocess.run([sys.executable,'-B',str(HERE/'test_boundaries.py')],check=True)
        prepare(dest,smoke,args.scip_cases)
        write(dest/'launches'/f'{time.time_ns()}.json',dict(action=args.action,cpus=cpus,mem_gib=mem,
              workers_limit=args.workers,scip_cases=args.scip_cases,manifest=sha(dest/'manifest.json')))
        for phase in ('fast','scip'):
            if args.action not in (phase,'full','check'):
                continue
            sizes=SIZES
            if phase=='scip' and smoke:
                sizes=(25,50,100,200) if mem>=22 else (25,50,100) if mem>=10 else (25,50)
            for n in sizes:
                gb=2 if phase=='fast' else {25:2,50:3,100:6,200:16}[n]
                count=min(args.scip_cases if phase=='scip' else CASES,cpus,args.workers,int((mem-3)//gb))
                if count<1:
                    raise RuntimeError(f'N={n}, {phase} needs more RAM. Completed cases saved in {dest}.')
                run_workers(dest,n,phase,1 if smoke else count,smoke)
        if smoke:
            checked=sorted(dest.glob('raw/*/*.json'))
            assert len(checked)==12+len(sizes)
            for n in SIZES:
                inits=[read(record_path(dest,n,0,m,0))['initial_actions'] for m in ['GA','SA']]
                if n in sizes:
                    inits.append(read(record_path(dest,n,0,'SCIP',0))['warm_actions'])
                assert all(a==inits[0] for a in inits)
            flag='CHECK OK' if tuple(sizes)==SIZES else 'PARTIAL CHECK'
            print(flag,'Excluded from formal analysis.',len(checked),'runs.')
            print('SCIP sizes tested:',[int(p.parent.name) for p in checked if 'SCIP' in p.name])
            return
        from report import report
        complete=report(dest)
        if args.action=='full' and not complete:
            raise RuntimeError('Incomplete or reference drift. Review summary/status.json and drl_differences.csv.')

if __name__=='__main__':
    main()
