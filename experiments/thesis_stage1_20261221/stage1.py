"""Run from root. Each invocation creates one exclusive output directory."""
import argparse
import json
import math
import sys
import time
from dataclasses import asdict
from pathlib import Path

from model import Scenario, require, evaluate
from protocol import D, ROOT, PHASE, sha, save, historical, seeds, Splits, batches, selection, preserves_coverage


def samples(spec, size, name, registry):
    from engine import generate, plain
    data = generate(spec.n, size, registry.plan[name])
    ids = registry.add(name, [plain(x) for x in data])
    return data, ids


def measure(m, inputs, ids, spec, out):
    from engine import decode, frozen, plain, default_collate, references, KW
    rows = []
    require(len(inputs)==len(ids), 'manifest length')
    for x, uid in zip(inputs, ids):
        t = time.monotonic()
        trace = dict(id=uid)
        try:
            if isinstance(m,str):
                frozen.lazy.clear()
                actions = frozen.rule(default_collate([x]),spec.n,m,KW,lambda a:None)
                trace['actions'] = [actions]
                row = evaluate(plain(x),actions,spec)
                row['scorer']=references(actions,plain(x),spec,row)
                row['verified']=True
            else:
                decode(m,[x],spec,False,trace)
                row = trace.pop('rows')[0]
        except Exception as e:
            save(out.with_suffix('.failed.json'),dict(**trace,error=repr(e)))
            raise
        rows.append(dict(**row,id=uid,actions=trace['actions'][0],elapsed=time.monotonic()-t))
    key = selection(rows,ids,spec.priority)
    totals = {k:sum(r[k] for r in rows) for k in ('pax','cargo','cargo_ontime','pax_rejected',
              'cargo_rejected','trips','km','energy_kwh','cargo_late_min','elapsed')}
    save(out,dict(selection_key=key,totals=totals,rows=rows))
    return key


def fit(spec, out, options, registry, val, architecture):
    from engine import torch, network, step
    torch.manual_seed(options.seed)
    model = network(spec,options.source_epoch,architecture)
    opt = torch.optim.AdamW(model.parameters(),lr=options.lr,weight_decay=1e-5)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=options.epochs,eta_min=options.lr*.01)
    best = None
    winner = None
    updates = 0
    # Include the untouched initialization; do not promote a worse fine-tune.
    for ep in range(options.epochs+1):
        if ep:
            data, ids = samples(spec,options.size,f'train_{ep}',registry)
            current = 0
            for i,sl in enumerate(batches(len(data),options.batch)):
                trace=dict(ids=ids[sl],epoch=ep,batch=i,lr=opt.param_groups[0]['lr'])
                path=out/f'train_{ep:03d}_{i:04d}.json'
                try:
                    current += int(step(model,opt,data[sl],spec,trace))
                except Exception as e:
                    save(path.with_suffix('.failed.json'),dict(error=repr(e),ids=ids[sl],
                                                              actions=trace.get('actions')))
                    raise
                save(path,trace)
            require(current>0, 'no usable gradient in this epoch')
            updates += current
            sched.step()
        key = measure(model,*val,spec,out/f'val_{ep:03d}.json')
        result = json.loads((out/f'val_{ep:03d}.json').read_text())['totals']
        if not ep:
            anchor = result
        # A deployable improvement must not sacrifice aggregate passenger,
        # total or on-time cargo coverage versus the same initialization.
        protected = preserves_coverage(anchor,result)
        save(out/f'gate_{ep:03d}.json',dict(eligible=protected,baseline=anchor,observed=result,key=key))
        if protected and (best is None or key < best):
            best = key
            dest = out/f'eligible_{ep:03d}.pt'
            state = dict(version=PHASE,epoch=ep,model_state_dict=model.state_dict(),
                         architecture=architecture,scenario=asdict(spec),key=key,updates=updates,
                         manifest_sha=sha(out/'manifest.json'))
            with dest.open('xb') as f:
                torch.save(state,f)
            winner = dict(epoch=ep,key=key,path=dest.name,sha256=sha(dest),updates=updates)
    save(out/'splits.json',registry.ids)
    save(out/'selected.json',dict(**winner,manifest_sha=sha(out/'manifest.json'),
                                  splits_sha=sha(out/'splits.json')))
    return winner


def final_test(folder, out):
    from engine import network, torch
    selected = json.loads((folder/'selected.json').read_text())
    for k in ('manifest','splits'):
        require(sha(folder/f'{k}.json')==selected[k+'_sha'], 'altered '+k)
    meta=json.loads((folder/'manifest.json').read_text())
    require(meta['sources']==sources() and meta['version']==PHASE, 'training source drift')
    registry=Splits(meta['seeds'])
    registry.ids=json.loads((folder/'splits.json').read_text())
    registry.seen={s for values in registry.ids.values() for s in values}
    path=folder/selected['path']
    require(sha(path)==selected['sha256'],'weight drift')
    ck=torch.load(path,map_location='cpu',weights_only=True)
    require(ck['manifest_sha']==selected['manifest_sha'] and ck['version']==PHASE, 'checkpoint drift')
    spec=Scenario(**ck['scenario'])
    model=network(spec,architecture=ck['architecture'])
    model.load_state_dict(ck['model_state_dict'],strict=True)
    test=samples(spec,meta['options']['test_size'],'test',registry)
    save(out/'manifest.json',dict(training=str(folder),selected=selected,seed=registry.plan['test']))
    measure(model,*test,spec,out/'test.json')
    save(out/'ids.json',registry.ids['test'])


def sources():
    return {f:sha(D/f) for f in ('model.py','engine.py','protocol.py','stage1.py','frozen.json')}


def create_manifest(options, spec, architecture, plan, out):
    from engine import torch, KW
    import numpy as np
    save(out/'manifest.json',dict(version=PHASE,python=sys.version,torch=str(torch.__version__),
        numpy=np.__version__,threads=torch.get_num_threads(),architecture=architecture,kwargs=KW,
        scenario=asdict(spec),limits=spec.limits(),options=vars(options),seeds=plan,sources=sources(),
        source=historical(spec.n,options.source_epoch) if options.source_epoch is not None else None))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['compare','fit','test'])
    parser.add_argument('--out',required=True)
    parser.add_argument('--training')
    parser.add_argument('--n',type=int,choices=[25,50,100,200])
    parser.add_argument('--cap',type=int)
    parser.add_argument('--priority',choices=['total','passenger'],default='total')
    parser.add_argument('--tie',choices=['physical','ontime'])
    parser.add_argument('--weights',nargs=3,type=float,default=[1.,1.,1.])
    parser.add_argument('--seed',type=int,default=61501)
    parser.add_argument('--source-epoch',type=int)
    parser.add_argument('--size',type=int,default=1024)
    parser.add_argument('--epochs',type=int,default=10)
    parser.add_argument('--batch',type=int,default=3)
    parser.add_argument('--lr',type=float)
    parser.add_argument('--cases',type=int,required=False,default=32)
    parser.add_argument('--test-size',type=int,default=200)
    opt = parser.parse_args()
    if opt.mode=='test':
        require(opt.training and len(sys.argv)==6, 'test only accepts --training and --out')
        dest=Path(opt.out)
        dest.mkdir(parents=True,exist_ok=False)
        final_test(Path(opt.training),dest)
        return
    require(opt.n and opt.cases>0 and opt.test_size>0 and opt.training is None, 'invalid experiment')
    n=opt.n
    require(opt.tie and (opt.tie=='physical' or opt.weights==[1.,1.,1.]), 'choose --tie physical or ontime; weights only for physical')
    spec=Scenario(n,opt.cap if opt.cap is not None else (n+5)//6,opt.priority,tuple(opt.weights),opt.tie)
    registry=Splits(seeds(opt.epochs))
    if opt.mode=='fit':
        require(opt.lr and math.isfinite(opt.lr) and opt.lr>0 and min(opt.batch,opt.size)>=2,'lr/size/batch')
        require(opt.seed not in registry.plan.values() and 0<=opt.seed<2**32,'model seed')
    else:
        require(n in (100,200) and opt.source_epoch is None and spec.cap==(n+5)//6,
                'paired comparison uses historical caps')
    from engine import ARCH, network
    out=Path(opt.out)
    out.mkdir(parents=True,exist_ok=False)
    create_manifest(opt,spec,ARCH,registry.plan,out)
    if opt.mode=='compare':
        dev=samples(spec,opt.cases,'development',registry)
        save(out/'splits.json',registry.ids)
        for ep in ((9,10) if n==100 else (6,7)):
            save(out/f'source_{ep}.json',historical(n,ep))
            measure(network(spec,ep),*dev,spec,out/f'e{ep}.json')
        for policy in ('TW','NN'):
            measure(policy,*dev,spec,out/f'{policy}.json')
    else:
        val=samples(spec,opt.cases,'validation',registry)
        fit(spec,out,opt,registry,val,ARCH)


if __name__=='__main__':
    main()
