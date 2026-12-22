"""Run from project root. Entrypoints prepare, worker. No edits to archived code."""
import ast,sys,os,time,json,hashlib,csv,platform,subprocess
from pathlib import Path
from unittest.mock import patch
P=Path(__file__).resolve().parent
E=P.parent
sys.path.insert(0,str(E/'thesis_stage1_20261221'))
from protocol import verify,historical,save,sha
from model import Scenario
from engine import network,decode,torch,frozen,plain,generate
import numpy as np
SEED=261222731
W={100:(10,9),200:(6,7)}
ref=frozen.lazy.reference
old=ref.Problem.search
assert ref.MAX_SEARCH_NODES==2000 and torch.get_num_threads()==1 and torch.get_num_interop_threads()==1
def file(base,name):
    h={s.split('  ',1)[1]:s.split('  ',1)[0]for s in (base/'SHA256SUMS').read_text().splitlines()}
    x=base/name
    assert sha(x)==h[name]
    return x
src=file(E/'thesis_static_departure_20261222','limits.py')
prune,=[z for z in ast.parse(src.read_text()).body if isinstance(z,ast.FunctionDef) and z.name=='prune']
exec(compile(ast.Module(body=[prune],type_ignores=[]),str(src),'exec'))
def identity(x):
    h=hashlib.sha256()
    for k in ('depot','loc','node_type','time_windows','demand_passenger','demand_cargo'):
        a=np.asarray(x[k],dtype='<f4');assert np.isfinite(a).all()
        h.update(k.encode());h.update(str(a.shape).encode());h.update(a.tobytes())
    return h.hexdigest()
def prepare(out):
    out.mkdir()
    meta=dict(seed=SEED,torch=torch.__version__,numpy=np.__version__,python=sys.version,system=platform.platform(),
        hashes={str(p.relative_to(E)):sha(p)for p in [src,P/'protocol.md',P/'experiment.py',*(E/'thesis_stage1_20261221'/j for j in ('engine.py','model.py','protocol.py','frozen.json'))]},inputs={})
    for n in W:
        x=generate(n,13,SEED)
        ids=list(map(identity,x))
        assert len(set(ids))==13
        base=E/'thesis_static_gradient_20261222'
        fp=file(base,f'split{n}/fingerprints{n}.csv')
        with fp.open(encoding='utf-8-sig')as f:prior=list(csv.DictReader(f))
        assert not set(ids)&{t['id']for t in prior}
        weights={}
        for e in W[n]:
            r=historical(n,e)
            assert sha(E.parent/r['file'])==r['sha256']
            weights[e]=r['sha256']
        path=out/f'n{n}.pt';torch.save(x,path)
        meta['inputs'][n]=dict(ids=ids,sha=sha(path),weights=weights,prior=len(prior),pools=sorted(set(t['pool']for t in prior)))
        print(n,len(x),len(prior),flush=True)
    save(out/'manifest.json',meta)
def sets(n,idx):
    order=W[n][::1 if idx%2==0 else -1]
    return [(e,v)for e in order for v in (['base','prune'] if (idx//2+W[n].index(e))%2==0 else ['prune','base'])]
def safety():
    while True:
        cpu=subprocess.check_output(['ps','-Ao','%cpu,comm'],text=True)
        foreign=sum(float(row.split()[0]) for row in cpu.splitlines()[1:]if row.strip())
        # CPU% includes these background workers. Do not start another decode under high load.
        if foreign<675:break
        print('load_wait',foreign,flush=True);time.sleep(15)
def once(net,x,n,e,i,variant):
    metrics=dict(queries=0,visits=0,bound=0,peak=0)
    trace={};counter=0
    def search(self,s,budget):
        nonlocal counter
        if budget[0]==0:
            metrics['queries']+=1;counter=0
        counter+=1;metrics['visits']+=1
        if counter==2001:metrics['bound']+=1
        if counter>2000 and variant=='prune':return None
        metrics['peak']=max(metrics['peak'],min(counter,2000))
        return (old if variant=='base' else prune)(self,s,budget)
    clear=frozen.lazy.clear
    def capture():
        metrics['lazy']=dict(frozen.lazy.STATS);metrics['guard']=dict(frozen.STATS)
        clear()
    t=time.perf_counter();c=time.process_time()
    error=None
    try:
        with patch.object(ref.Problem,'search',search),patch.object(frozen.lazy,'clear',capture):
            decode(net,[x],Scenario(n,(n+5)//6),False,trace)
    except Exception as exc:
        import traceback
        error=traceback.format_exc()
    cpu=time.process_time()-c;elapsed=time.perf_counter()-t
    return dict(n=n,e=e,i=i,variant=variant,id=identity(x),elapsed=elapsed,cpu=cpu,stats=metrics,error=error,trace=trace)
def worker(inp,out,index):
    out.mkdir()
    meta=json.loads((inp/'manifest.json').read_text())
    assert all(sha(E/k)==v for k,v in meta['hashes'].items())
    data={};models={}
    for n in W:
        m=meta['inputs'][str(n)]
        path=inp/f'n{n}.pt';assert sha(path)==m['sha']
        data[n]=torch.load(path,weights_only=True,map_location='cpu')
        assert list(map(identity,data[n]))==m['ids']
        for e in W[n]:
            net=network(Scenario(n,(n+5)//6),e)
            models[n,e]=net.eval().requires_grad_(False)
    save(out/'meta.json',dict(worker=index,threads=torch.get_num_threads(),pid=os.getpid(),start=time.time(),src=sha(P/'experiment.py'),manifest=sha(inp/'manifest.json')))
    torch.manual_seed(SEED)
    for n in [100,200]:
        # Untimed network embedding thermal warmup for this architecture.
        from engine import default_collate
        with torch.no_grad():
            net=models[n,W[n][0]]
            b=default_collate([data[n][12]])
            net.embedder(net._init_embed(b))
    for i in range(index,12,3):
        for n in ([100,200] if (i//3+index)%2==0 else [200,100]):
            for j,(e,v) in enumerate(sets(n,i)):
                safety()
                rec=once(models[n,e],data[n][i],n,e,i,v)
                save(out/f'r{n}_{i:02d}_{j}.json',dict(slot=j,**rec))
                print(time.strftime('%T'),n,i,e,v,round(rec['elapsed'],2),rec['stats']['bound'],rec['error'] or 'ok',flush=True)
                if rec['error'] and 'Invalid:' not in rec['error']:raise RuntimeError(rec['error'])
    save(out/'done.json',dict(end=time.time(),count=len(list(out.glob('r*.json')))))
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='prepare':prepare(P/sys.argv[2])
    elif mode=='worker':worker(P/sys.argv[2],P/sys.argv[3],int(sys.argv[4]))
    else:raise ValueError(mode)
