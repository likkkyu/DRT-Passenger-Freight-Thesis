"""Read summaries and data; hash every tensor used for decoding, independent of pickle serialization."""
from pathlib import Path
import os,sys,json,csv,hashlib,time,collections,itertools
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
R=D.parent/'shenzhen_real_road_20261112'
BASE=R/'formal_p1_v1'
sys.path[:0]=[str(R),str(ROOT)]
import torch
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
from smoke_matrix_aware_decode import MODEL_KEYS,build_model,split_actions
from train_matrix_aware_finetune import STATE_KWARGS,select_batch,audit_routes
from problem_mcvrptw_v2 import Config,MCVRPPDTW
from road_route_engine import RoadRouteEngine
def check(x,*msg):
    if not x:raise ValueError(msg)
def fresh(v):
    a=D/v
    check(a.parent==D and not a.exists(),'fresh')
    a.mkdir()
    return a
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_text())
def write(f,j):
    with f.open('x') as h:json.dump(j,h,ensure_ascii=False,separators=(',',':'))
def table(f,t):
    with f.open('x',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(t[0]));w.writeheader();w.writerows(t)
def rows(f):
    with f.open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
plan=read(BASE/'plan.json')
profile=plan['normalization_profile']
physical=plan['physical_config']
tags={'map64':'road_training_pool_seed2026111301','map256':'road_training_pool_seed2026111302_n256',
      'pre4':'road_native_preflight_seed2026111303_n4','native256':'road_native_training_pool_v3_seed2026111304_n256',
      'native512':'road_native_training_pool_v3_merged_n512','native128':'road_native_formal_test_v1_seed2026111401_n128',
      'P1':'formal_p1_v1/road_cases'}
def opening(name):
    f=R/(tags[name]+'.pt')
    h=sha(f)
    ref=read(f.with_suffix('.json')) if name!='P1' else plan
    check(h==ref['road_cases_sha256' if name=='P1' else 'sha256'],'file',f)
    a=torch.load(f,map_location='cpu',weights_only=True)['data']
    check(len(a)==int(ref['samples']),'size')
    return a,h
def identity(x):
    h=hashlib.sha256()
    for k in sorted(MODEL_KEYS):
        v=x[k]
        h.update(k.encode())
        if torch.is_tensor(v):
            h.update(str((v.shape,v.dtype)).encode());h.update(v.contiguous().numpy().tobytes())
        else:h.update(str(v).encode())
    return h.hexdigest()
def inspect(out):
    pools={};idx=[];matched={};pairs=[];detail=[]
    for name in tags:
        a,h=opening(name)
        vals=[]
        for i,x in enumerate(a):
            tw=x['time_windows'].double()
            mat=x['road_travel_time_matrix_hours'].double()
            early=(tw[:50,0]-10-mat[0,1:51])*60
            # Lower delivery window beyond physically earliest direct travel is a necessary condition for waiting.
            waits=(tw[50:,0]-tw[:50,0]-.05-mat[1:51,51:].diagonal())*60
            pax=x['node_type'][:50].reshape(-1).bool()
            vals.append(dict(name=name,i=i,sha=identity(x),early=(early< -1.e-5).sum().item(),
                max_early=max(0.,-early.min().item()),early_pax=((early< -1.e-5)&pax).sum().item(),
                wait_pax=((waits>1.e-4)&pax).sum().item(),max_wait=max(0.,waits[pax].max().item()) if pax.any() else 0))
        pools[name]=vals;matched[h]=name
        idx.extend(vals);v=set(q['sha'] for q in vals)
        print(name,len(vals),len(v),sum(q['early'] for q in vals),sum(q['early']>0 for q in vals),flush=True)
    for a,b in itertools.combinations(tags,2):
        sa,sb=[set(w['sha'] for w in pools[v]) for v in [a,b]]
        pairs.append(dict(a=a,b=b,common=len(sa&sb)))
    manifest={}
    for f in sorted(R.glob('road*/protocol.json')):
        p=read(f)
        if 'training_indices' not in p:continue
        run=f.parent.name
        report=read(f.parent/'report.json')
        check(p['pool_sha256'] in matched and report['status']=='completed','report')
        tag=matched[p['pool_sha256']]
        base=p['initial_checkpoint_sha256']
        spec=next(q for q in plan['models'] if q['sha256']==base)
        check(sha(Path(spec['checkpoint']))==base,'source model')
        ids=set()
        for split,key in [('train','training_indices'),('valid','validation_indices')]:
            z=[pools[tag][j] for j in p[key]]
            check(not ids.intersection(p[key]) and len(set(p[key]))==len(z),'split')
            ids.update(p[key])
            manifest[run,split]=set(a['sha'] for a in z)
            detail.append(dict(run=run,tag=tag,split=split,rows=len(z),distinct=len(manifest[run,split]),
                release_cases=sum(a['early']>0 for a in z),early=sum(a['early'] for a in z),early_pax=sum(a['early_pax'] for a in z),
                max_early=max(a['max_early'] for a in z),wait_pax=sum(a['wait_pax'] for a in z),max_wait=max(a['max_wait'] for a in z),
                init=spec['seed'],seed=p['seed'],batch=p['batch_size'],epochs=len(report['epochs']),baseline=p.get('reinforce_baseline','unspecified'),
                protocol_sha=sha(f),report_sha=sha(f.parent/'report.json')))
        check(ids==set(range(len(pools[tag]))),'partition')
    test=set(a['sha'] for a in pools['native128'])
    leakage=[]
    for run,split in manifest:
        if split!='valid':continue
        train=manifest[run,'train'];val=manifest[run,split]
        for other,mode in manifest:
            if mode!='valid':continue
            leakage.append(dict(run=run,other=other,train_valid=len(train&manifest[other,'valid']),valid_common=len(val&manifest[other,'valid']),
                own_train_test=len(train&test),own_valid_test=len(val&test)))
    table(out/'runs.csv',detail);table(out/'samples.csv',idx);table(out/'pools.csv',pairs);table(out/'overlap.csv',leakage)
    files=[ROOT/v for v in ['problem_mcvrptw_v2.py','state_mcvrptw_v2.py','nets/attention_model.py','evaluate_model.py','run_training_optimized.py',
        'experiments/sensitivity_20261030/timing_candidate.py']]+[R/v for v in ['train_matrix_aware_finetune.py','smoke_matrix_aware_decode.py','road_route_engine.py','road_audit.py','formal_p1_v1/plan.json']]
    write(out/'sources.json',dict(pools=matched,files={str(f.relative_to(ROOT)):sha(f) for f in files},
        python=sys.version,torch=torch.__version__,profile=profile))
if __name__=='__main__':inspect(fresh(sys.argv[1]))
