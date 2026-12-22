"""Load the fixed reservation experiment, keeping all existing outputs read-only."""
import csv,hashlib,json,sys
from pathlib import Path

D=Path(__file__).resolve().parent
E=D.parent
ROOT=E.parent
L=E/'thesis_reward_20261221/load'
LAB=E/'thesis_static_lab_20261221'
SEEDS=(241,523,809)
sys.path[:0]=[str(E/p) for p in ('audit_v2_20261126','hard4_lns_20261106','thesis_stage1_20261221')]
from route_engine import RouteEngine
from cached_insertion import best_insertion
from model import Scenario,evaluate

def check(test,*msg):
    if not test:
        raise ValueError(msg)
def sha(f):
    with f.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()
def read(f):
    return json.loads(f.read_text())
def write(f,data):
    with f.open('x') as stream:
        json.dump(data,stream,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def table(f,data):
    with f.open('x',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)

def folder(tag):
    path=D/tag
    check(path.parent==D and not path.exists(),tag)
    path.mkdir()
    return path

def load():
    freeze=read(D/'inputs/scenarios.json')
    for p,h in freeze['lock'].items():
        check(sha(ROOT/p)==h,'changed',p)
    for i,x in enumerate(freeze['samples']):
        b=read(L/f'cases/{i:03d}.json')
        check(freeze['ids'][i]==b['id'],'scene',i)
        yield i,b,RouteEngine(x,freeze['config'],freeze['profile'])

def build(tag):
    import os
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[k]='1'
    sys.path.insert(0,str(LAB))
    import data
    lock=read(L/'lock.json')
    for p,h in lock.items():
        check(sha(ROOT/p)==h,p)
    for p in [L/'lock.json',L/'witness.json',*(L/f'result_{j}.json' for j in SEEDS)]:
        lock[str(p.relative_to(ROOT))]=sha(p)
    config=data.ac.parameters(data.Config)
    check(config['ALPHA_REJECT']==575,'penalty')
    profile=read(LAB/'data/profile.json')
    rows=data.MCVRPPDTWDataset(num_samples=64,graph_size=50,seed=261221913).data
    ids=[data.fp(x) for x in rows]
    check(len(set(ids))==64 and ids==[read(L/f'cases/{i:03d}.json')['id'] for i in range(64)],'regeneration')
    samples=[{k:x[k].tolist() for k in ('depot','loc','time_windows','node_type','demand_passenger','demand_cargo')} for x in rows]
    write(folder(tag)/'scenarios.json',dict(seed=261221913,ids=ids,config=config,profile=profile,samples=samples,lock=lock))
    print(len(samples),len(lock),config['CARGO_CAPACITY'])

if __name__=='__main__':
    build(sys.argv[1])
