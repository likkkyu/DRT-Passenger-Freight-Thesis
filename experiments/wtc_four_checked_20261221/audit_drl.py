"""Replay the original DRL cohort using the exported production worker and independent cost checks.
Usage: python -B audit_drl.py PATH_TO_UNPACKED_EXPERIMENT_SCRIPTS OUT SHARD SHARDS
"""
from pathlib import Path
import sys
package=Path(sys.argv[1]).resolve()
dest=Path(sys.argv[2]).resolve()
shard,shards=map(int,sys.argv[3:5])
sys.path.insert(0,str(package))
from worker import solve,tensors
from protocol import *
import decoder as drl

def run():
    ix=verify_inputs()
    for n in reversed(SIZES):
        cfg=config(n)
        model,c,p,kw=drl.setup(n)
        data=dataset(n)
        assert drl.torch.get_num_threads()==1 and not model.training
        inputs=read(DATA/'index.json')['inputs']
        used={}
        for mod in list(sys.modules.values()):
            filename=getattr(mod,'__file__',None)
            if filename and Path(filename).is_file() and Path(filename).resolve().is_relative_to(ROOT):
                path=Path(filename).resolve()
                name=str(path.relative_to(ROOT))
                if name.startswith('experiments/wtc_four_'):
                    continue
                assert inputs.get(name)==sha(path), name
                used[name]=inputs[name]
        if shard==0:
            write(dest/f'n{n}_loaded.json',dict(model=cfg['model'],config=c,kwargs=kw,
                profile=p,loaded=used,manifest=ix,torch=drl.torch.__version__,network=str(model)))
        for i in range(shard,ORIGINAL[n],shards):
            row=data[i]
            sample=tensors(row['sample'])
            assert drl.fingerprint(sample)==row['scenario']
            result=solve(row,'DRL',0,(c,p,model,kw,sample),False)
            assert drl.fingerprint(sample)==row['scenario']
            result['run_id']=ix
            validate(result,row,'DRL',0,p,ix)
            try:
                independent=drl.ac.verify_actions(sample,result['actions'],n,c,p)
                result['independent']=independent
                assert sum(independent['completed_per_trip'])==result['audit']['total']
                assert abs(result['audit']['objective']-independent['cost']['objective'])<1e-5
            except Exception as e:
                result['crosscheck_error']=repr(e)
                print(n,i,str(e)[:240],flush=True)
            write(dest/'raw'/str(n)/f'{i:03d}.json',result)
            if i%20==shard:
                print(n,i,result['stats'],flush=True)
        print('done',n,shard,flush=True)

if __name__=='__main__':
    run()
