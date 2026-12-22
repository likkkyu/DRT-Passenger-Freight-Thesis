import sys,ast,types,gzip
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLDER=HERE.parent/'thesis_static_legacy_stop_20261222'
sys.path.insert(0,str(OLDER))
from source import *
import legacy
VERSION='a00180e'
SEED=261222570
def new():
    out=HERE/sys.argv[1];check(out.parent==HERE);out.mkdir();return out
def training_func(name):
    src=git('show',VERSION+':run_training_optimized.py')
    node,=[f for f in ast.walk(ast.parse(src))if isinstance(f,ast.FunctionDef) and f.name==name]
    node.decorator_list=[]
    env={'torch':torch}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'archived_trainer','exec'),env)
    return env[name]
def fingerprint(x):
    h=hashlib.sha256()
    for k in ('depot','loc','node_type','time_windows','demand_passenger','demand_cargo'):
        t=np.asarray(x[k],dtype='<f4');check(np.isfinite(t).all())
        h.update(k.encode());h.update(str(t.shape).encode());h.update(t.tobytes())
    return h.hexdigest()
def main(out):
    ar,_=legacy.init(VERSION,out)
    get=training_func('_training_dataset_seed')
    record=[];scores=[];meta={};t=time.monotonic()
    for n in [int(sys.argv[2])]:
        opt=read(LINE/'args.json')[str(n)]
        fake=types.SimpleNamespace(args=types.SimpleNamespace(**opt))
        check(opt['seed']==1234 and not opt['enable_rideshare_curriculum'] and not any(v for k,v in opt.items() if k.endswith('override')))
        check((opt['epoch_size'],opt['batch_size'],opt['n_epochs'])==(1024,3,10))
        old=read(OLDER/f'cal{n}/samples.json')
        seen={}
        def keep(name,ids):
            for tag,prior in seen.items():
                scores.append(dict(n=n,first=tag,second=name,overlap=len(set(ids)&set(prior))))
            for j,key in enumerate(ids):record.append(dict(n=n,pool=name,j=j,id=key))
            seen[name]=ids
            print(n,name,len(ids),len(set(ids)),round(time.monotonic()-t,1),flush=True)
        def collect(name,seed,size):
            data=legacy.ds(num_samples=size,graph_size=n,seed=seed)
            if name in old:check(old[name]==[identity(z)for z in data],name)
            keep(name,[fingerprint(z)for z in data])
        collect('valid',1234,500);collect('calibration',1234,len(old['calibration']))
        f=HERE.parent/f'thesis_pair_20261221/n{n}_samples.pt'
        h=dict((s.split('  ',1)[1],s.split('  ',1)[0])for s in (f.parent/'SHA256SUMS').read_text().splitlines())
        check(sha(f.read_bytes())==h[f.name])
        x=torch.load(f,map_location='cpu',weights_only=True)
        if isinstance(x,dict):print('container',list(x)[:8],flush=True)
        keep('dev',[fingerprint(z)for z in x])
        f2=HERE.parent/f'wtc_four_20261221/frozen/n{n}.jsonl.gz'
        with gzip.open(f2)as src:rows=[json.loads(s)for s in src]
        check(sorted(r['i']for r in rows)==list(range(-1,200)))
        keep('formal',[fingerprint(z['sample'])for z in rows if z['i']>=0])
        keep('warmup',[fingerprint(z['sample'])for z in rows if z['i']==-1])
        meta[n]=dict(dev=sha(f.read_bytes()),formal=sha(f2.read_bytes()))
        collect('gradient',SEED,19)
        for ep in range(int(sys.argv[3]),int(sys.argv[4])+1):
            seed=get(fake,ep);check(seed==1234+1000*ep)
            collect(f'train{ep}',seed,1024)
            save(out/f'epoch{ep}.json',seen[f'train{ep}'])
        check(len(seen['dev'])==32 and len(seen['formal'])==200)
        table(out/f'fingerprints{n}.csv',[v for v in record if v['n']==n])
        table(out/f'overlap{n}.csv',[v for v in scores if v['n']==n])
    save(out/'source.json',meta)
if __name__=='__main__':main(new())
