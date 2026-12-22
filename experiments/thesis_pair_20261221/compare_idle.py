"""Independent, single-threaded, idle-only paired diagnostic on Linux."""
import os, sys, time, json, hashlib, datetime, traceback
from pathlib import Path
from argparse import Namespace
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'thesis_stage1_20261221'))
from protocol import historical, sha, save, seeds, Splits, selection, verify
from stage1 import samples, measure, create_manifest
from model import Scenario
from paired import compare

OUT=ROOT/'pairs'
CG=Path('/sys/fs/cgroup')
EPOCHS={100:(10,9),200:(6,7)}
CASES=32

def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')

def status(stage, **kw):
    f=OUT/'next.json'
    f.write_text(json.dumps(dict(stage=stage,pid=os.getpid(),timestamp=stamp(),**kw)))
    f.replace(OUT/'status.json')
    print(stamp(),stage,kw,flush=True)

def cpus():
    return {int(k[3:]):list(map(int,x[:8])) for k,*x in (v.split() for v in Path('/proc/stat').read_text().splitlines())
            if k.startswith('cpu') and k[3:].isdigit()}

def wait_idle():
    assert os.sched_getscheduler(0)==os.SCHED_IDLE
    while True:
        if (OUT/'PAUSE').exists():
            status('operator_pause')
            time.sleep(60)
            continue
        a=cpus()
        time.sleep(.6)
        b=cpus()
        frac={i:(b[i][3]-a[i][3])/max(1,sum(b[i])-sum(a[i])) for i in a}
        mem=(int((CG/'memory.max').read_text())-int((CG/'memory.current').read_text()))/2**30
        pressure=float((CG/'cpu.pressure').read_text().split()[1].split('=')[1])
        idle=sum(frac[i] for i in POOL)
        allowed=[]
        for i in POOL:
            siblings=Path(f'/sys/devices/system/cpu/cpu{i}/topology/thread_siblings_list').read_text().strip()
            if all(frac[int(j)]>.85 for j in siblings.split(',')):
                allowed.append(i)
        if allowed and idle>=2.6 and mem>10 and pressure<1.0:
            target=max(allowed,key=lambda i:frac[i])
            os.sched_setaffinity(0,{target})
            return dict(cpu=target,free_cores=round(idle,2),memory_headroom_gib=round(mem,1),psi=pressure)
        status('waiting_resources',idle=idle,memory=mem,pressure=pressure)
        time.sleep(30)

def main():
    verify()
    status('preflight',**wait_idle())
    from engine import ARCH, network, torch
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    assert torch.__version__.split('+')[0]=='2.6.0'
    save(OUT/'protocol.json',dict(cases=CASES,models=EPOCHS,development=713020003,priority='total',tie='ontime',
          scheduler='SCHED_IDLE',pool=sorted(POOL),program=sha(Path(__file__)),order='alternate by index, greedy'))
    jobs={}
    for n,eps in EPOCHS.items():
        spec=Scenario(n,(n+5)//6,tie='ontime')
        directory=OUT/f'n{n}'
        directory.mkdir()
        opts=Namespace(mode='compare',n=n,cases=CASES,priority='total',tie='ontime',source_epoch=None,seed=61501)
        registry=Splits(seeds(1))
        create_manifest(opts,spec,ARCH,registry.plan,directory)
        torch.manual_seed(opts.seed)
        models={}
        for ep in eps:
            save(directory/f'source_{ep}.json',historical(n,ep))
            models[f'e{ep}']=network(spec,ep)
        status('sampling',n=n,**wait_idle())
        data,ids=samples(spec,CASES,'development',registry)
        save(directory/'splits.json',registry.ids)
        torch.save(data,directory/'samples.pt')
        save(directory/'inputs.json',dict(sha=sha(directory/'samples.pt')))
        jobs[n]=(spec,directory,models,data,ids)
    completed=0
    for group in ('models','rules'):
        for idx in range(CASES):
            for n,(spec,directory,models,data,ids) in jobs.items():
                policies=models if group=='models' else {'NN':'NN','TW':'TW'}
                for label in list(policies)[::1 if idx%2==0 else -1]:
                    resources=wait_idle()
                    status('running',n=n,i=idx,policy=label,completed=completed,**resources)
                    dest=directory/f'{label}_{idx:02d}.json'
                    measure(policies[label],[data[idx]],[ids[idx]],spec,dest)
                    completed+=1
                if idx==CASES-1:
                    for label in policies:
                        rows=[json.loads((directory/f'{label}_{i:02d}.json').read_text())['rows'][0] for i in range(CASES)]
                        key=selection(rows,ids,spec.priority)
                        assert all(r['scorer']=='native+referee' for r in rows)
                        save(directory/f'{label}.json',dict(selection_key=key,rows=rows))
                    if group=='rules':
                        save(directory/'paired.json',compare(directory))
        status(group+'_complete',completed=completed)
    status('complete',completed=completed)

if __name__=='__main__':
    POOL=os.sched_getaffinity(0)
    OUT.mkdir(exist_ok=False)
    try:
        main()
    except Exception:
        status('failed',error=traceback.format_exc()[-1800:])
        raise
