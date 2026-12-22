"""Common scope, paths and immutable data for the four-scale WTC comparison."""
import hashlib
import json
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Assertions are required. Remove -O and PYTHONOPTIMIZE.")
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[key] = '1'

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
os.chdir(ROOT)
DATA = ROOT/'experiments/wtc_four_20261221/frozen'
TIMING = ROOT/'wtc2027_zh/版本A_取送排序与客货履约_20261220/核验/timing'
SUPP = ROOT/'wtc2027_zh/版本A_排序与训练稳健性_20261220/核验'
SOLVER = ROOT/'experiments/mip_scip_20261106'
sys.path[:0] = [str(TIMING), str(SUPP/'ga_sa'), str(SOLVER)]
from replay import replay, digest

CASES = 200
SIZES = (25, 50, 100, 200)
ORIGINAL = {25:30, 50:30, 100:100, 200:100}
BUDGET = {25:0.74, 50:1.46, 100:3.62, 200:11.18}
REPEATS = {'GA':5, 'SA':5, 'SCIP':1, 'DRL':1}
SCIP_SECONDS = 300
SCIP_SEED = 1234
SCIP_TOL = 1e-7
BOOTSTRAPS = 20000

def read(p):
    return json.loads(p.read_text(encoding='utf-8'))

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',',':'))

def write(p, obj):
    p.parent.mkdir(exist_ok=True, parents=True)
    tmp = p.with_name(p.name+f'.{os.getpid()}.tmp')
    tmp.write_text(encode(obj)+'\n', encoding='utf-8')
    os.replace(tmp,p)

def seed_for(n,i,m,r):
    if m == 'DRL':
        return None
    if m == 'SCIP':
        return SCIP_SEED
    return 2026122034 + n*10000 + i*10 + int(m=='SA') + r*10000000

def config(n):
    return read(ROOT/read(DATA/'index.json')['config'][str(n)])

def verify_inputs():
    ix = read(DATA/'index.json')
    for path,h in ix['inputs'].items():
        if sha(ROOT/path) != h:
            raise ValueError('Frozen source or input changed: '+path)
    return sha(DATA/'index.json')

def dataset(n):
    import gzip
    with gzip.open(DATA/f'n{n}.jsonl.gz','rt',encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream]
    assert [r['i'] for r in rows] == list(range(CASES))+[-1]
    assert len(set(r['scenario'] for r in rows))==CASES+1
    for row in rows:
        assert row['n']==n and ('reference' in row)==(0<=row['i']<ORIGINAL[n])
        assert digest(row['sample'])==row['scenario']
    return rows

def record_path(dest,n,i,m,r):
    return dest/'raw'/str(n)/f'{i:03d}_{m}_{r}.json'

def validate(rec,row,m,r,profile,run_id,smoke=False):
    n,i = row['n'],row['i']
    assert rec['run_id']==run_id and rec['smoke']==smoke
    assert (rec['n'],rec['i'],rec['method'],rec['repeat'],rec['scenario'])==(n,i,m,r,row['scenario'])
    assert rec['seed']==seed_for(n,i,m,r) and rec['elapsed_s']>0
    check=replay(row['sample'],rec['actions'],n,profile)
    assert rec['audit']==check
    s=rec['stats']
    if m=='SCIP':
        assert s['time_limit_seconds']==(1 if smoke else SCIP_SECONDS)
        assert s['threads']==1 and s['min_completed_per_dispatch']==4
        assert s['seed']==SCIP_SEED and s['feasibility_tolerance']==SCIP_TOL
        assert s['warm_start_added'] and s['status'] in ('optimal','timelimit','gaplimit')
        initial=replay(row['sample'],rec['warm_actions'],n,profile)
        assert initial==rec['warm_audit'] and check['objective']<=initial['objective']+.02
        assert abs(check['objective']-s['objective'])<=.02 and s['completed']==check['total']
    elif m=='DRL':
        assert s['decode']=='greedy_full' and s['search_cap']==2000
        assert abs(s['tensor_objective']-check['objective'])<.02, 'DRL score and route disagree'
        if 'reference' in row:
            target=row['reference']
            assert s['reference_match']==(target['plan_sha']==check['plan_sha'] and target['calls']==s['calls'])
            assert s['served_delta']==check['total']-target['total']
            if smoke and (not s['reference_match'] or s['served_delta']):
                raise ValueError(f'DRL preflight differs at N={n}, i={i}, inspect recorded mismatch.')
    else:
        assert s['seed']==rec['seed'] and s['evaluations']>0
        initial=replay(row['sample'],rec['initial_actions'],n,profile)
        assert abs(initial['objective']-s['objective'][0])<1e-5
        assert check['objective']<=initial['objective']+1e-5
        assert s['budget_s']==(.45 if smoke else BUDGET[n])
        assert s['submitted_ns']<=int(s['budget_s']*1e9)
        assert abs(check['objective']-s['objective'][-1])<1e-5
    return check
