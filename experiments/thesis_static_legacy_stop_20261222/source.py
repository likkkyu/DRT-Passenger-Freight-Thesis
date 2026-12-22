from pathlib import Path
import os,sys,json,hashlib,subprocess,time,csv,tempfile
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
import torch,numpy as np
torch.set_num_threads(1);torch.set_num_interop_threads(1)
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
LINE=D.parent/'static_lineage_audit_20261221'
def check(b,*msg):
    if not b:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(f):return json.loads(f.read_text())
def table(f,rows):
    with f.open('x',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,list(rows[0]));w.writeheader();w.writerows(rows)
def save(f,v):
    with f.open('x',encoding='utf-8') as stream:json.dump(v,stream,ensure_ascii=False,indent=1)
def fresh(d):
    p=D/d
    check(p.parent==D);p.mkdir();return p
def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args])
def deploy(v,out):
    check(v in ('a00180e','6af5ca0','86f0593'))
    folder=tempfile.TemporaryDirectory(prefix='legacy-code-')
    d=Path(folder.name);src={}
    for name in git('ls-tree','-r','--name-only',v,'nets','utils','state_mcvrptw_v2.py','problem_mcvrptw_v2.py','run_training_optimized.py').decode().splitlines():
        if not name.endswith('.py'):continue
        a=git('show',v+':'+name)
        (d/name).parent.mkdir(exist_ok=True)
        (d/name).write_bytes(a);src[name]=sha(a)
    save(out/'code.json',dict(commit=git('rev-parse',v).decode().strip(),files=src,python=sys.version,torch=torch.__version__,numpy=np.__version__))
    sys.path.insert(0,str(d))
    return folder
def checkpoint(n,epoch):
    with (LINE/'checkpoints.csv').open(encoding='utf-8-sig') as f:
        rec=next(r for r in csv.DictReader(f) if int(r['n'])==n and int(r['epoch'])==epoch and 'objective' not in r['file'] and 'final' not in r['file'])
    f=ROOT/rec['file']
    check(sha(f.read_bytes())==rec['sha256'],'checkpoint')
    a=torch.load(f,map_location='cpu',weights_only=True)
    check(a['epoch']==epoch and {k:v for k,v in a['args'].items() if k not in ('save_dir','normalization_dir')}==read(LINE/'args.json')[str(n)],'args')
    return a,rec['sha256']
def identity(x):
    h=hashlib.sha256()
    for k,t in sorted(x.items()):
        h.update(k.encode())
        if torch.is_tensor(t):
            h.update(str((t.shape,t.dtype)).encode());h.update(t.numpy().tobytes())
        else:h.update(str(t).encode())
    return h.hexdigest()
def batch_of(items):
    return {k:torch.stack([r[k] for r in items],dim=0) if torch.is_tensor(v) else v for k,v in items[0].items()}
