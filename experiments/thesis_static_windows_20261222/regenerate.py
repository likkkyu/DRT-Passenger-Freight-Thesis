"""Capture the discrete period draws without changing Torch random state."""
import sys,os,json,hashlib,gzip,csv,time
from pathlib import Path
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
D=Path(__file__).resolve().parent
R=D.parents[1]
F=D.parent/'wtc_four_20261221/frozen'
SNAP=D.parent/'evaluation_alignment_20261103/snapshot'
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def run(out):
    assert __debug__ and out.parent==D
    cfg=json.loads((F/'index.json').read_text())
    p=SNAP/'problem_mcvrptw_v2.py'
    assert h(p)==cfg['inputs'][str(p.relative_to(R))]
    sys.path.insert(0,str(SNAP))
    import problem_mcvrptw_v2 as generator
    from unittest.mock import patch
    from collections import Counter
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    assert Path(generator.__file__).resolve()==p and torch.__version__==cfg['generation_torch']
    draw=torch.multinomial
    start=time.monotonic()
    inventory=json.loads((D.parent/'thesis_static_mac_close_20261222/closed/inputs.json').read_text())
    def watch(probs,k,*args,**kwargs):
        v=draw(probs,k,*args,**kwargs)
        assert k==1 and len(probs)==3
        capture.append((int(v.item()),tuple(probs.tolist())))
        return v
    out.mkdir()
    records=[]
    with (out/'periods.csv').open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['n','i','seed','pos','scenario','draws'])
        for n in (25,50,100,200):
            path=F/f'n{n}.jsonl.gz'
            assert h(path)==inventory[str(path.relative_to(R))]
            with gzip.open(path,'rt') as stream:raw={r['i']:r for r in map(json.loads,stream)}
            assert len(raw)==201
            for offset,count,seed in [(0,30,20261220+n),(30,70,20270220+n),(100,100,20281221+n),(-1,1,20270420+n)]:
                capture=[]
                with patch.object(torch,'multinomial',watch):
                    ds=generator.MCVRPPDTWDataset(num_samples=count,graph_size=n,seed=seed)
                assert len(capture)==n*count
                for j in range(count):
                    i=offset+j
                    z=raw.pop(i)
                    s={k:v.tolist() if hasattr(v,'tolist') else v for k,v in ds[j].items()}
                    assert (seed,j)==(z['data_seed'],z['within_batch'])
                    assert digest(s)==z['scenario']==digest(z['sample']),(n,i,'data')
                    labels=''
                    for a,(tag,probs) in enumerate(capture[j*n:(j+1)*n]):
                        target=(.56,.29,.15) if s['node_type'][a] else (.58,.28,.14)
                        assert max(abs(u-v) for u,v in zip(probs,target))<1.e-6
                        labels+=str(tag)
                    writer.writerow([n,i,seed,j,z['scenario'],labels])
                records.append(dict(n=n,offset=offset,count=count,seed=seed))
                print(n,offset,count,round(time.monotonic()-start,1),flush=True)
            assert not raw
    (out/'meta.json').write_text(json.dumps(dict(torch=torch.__version__,numpy=generator.np.__version__,
        generator=h(p),index=h(F/'index.json'),records=records,program=h(Path(__file__)),
        seconds=time.monotonic()-start),indent=2)+'\n')

if __name__=='__main__':run(D/sys.argv[1])
