"""Standalone policies and timed calls. Run only via run.py from project root."""
import os, sys, json, math, time, hashlib, tempfile
from pathlib import Path
from unittest.mock import patch
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import torch
torch.set_num_interop_threads(1)
torch.set_num_threads(1)
from torch.utils.data import default_collate
if not __debug__: raise RuntimeError("Use assertions")
here=Path(__file__).resolve().parent
root=Path.cwd()
ref=root/'wtc2027_zh/版本A_规模表现与运力敏感性分析_20261220/核验/common/serial'
sys.path.insert(0,str(root/'experiments/drl_canonical_audit_20261115'))
import audit_common as ac
from evaluate_lazy_v4_canonical import install_lazy_patches
import admission_lazy_v4 as lazy,clock_patch
from run_v3 import install_policy
from problem_mcvrptw_v2 import MCVRPPDTWDataset,MCVRPPDTW
from evaluate_model import build_model_from_checkpoint
from completion_guard import STATS
with tempfile.TemporaryDirectory() as tmp:
    with patch.object(clock_patch,'P',Path(tmp)),patch.object(lazy,'__file__',str(Path(tmp)/'admission_lazy_v4.py')):
        install_lazy_patches()
install_policy('learned')
assert lazy.reference.MAX_SEARCH_NODES==2000
t=time.monotonic_ns
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fingerprint(d):return hashlib.sha256(json.dumps(ac.lists(d),sort_keys=True).encode()).hexdigest()
def setup(n):
    cfg=json.loads((ref/f'n{n}.json').read_text())
    p=ac.profile(n)
    ac.Config.set_normalization_profile(n,p)
    c=ac.parameters(ac.Config)
    assert p==cfg['profile'] and c==cfg['config']
    assert cfg['seed']==20261220+n
    w=root/cfg['model']['path']
    assert sha(w)==cfg['model']['sha256']
    ck=torch.load(w,map_location='cpu',weights_only=False)
    assert ck['normalization_profile']==p
    model=build_model_from_checkpoint(ck,torch.device('cpu'))
    model.load_state_dict(ck['model_state_dict'],strict=True)
    model.eval()
    model.set_decode_type('greedy')
    return model,c,p,cfg['kwargs']

def rule(inp,n,policy,kw,record):
    """No model object, logits or embeddings used by either fixed rule."""
    state=MCVRPPDTW.make_state(inp,**kw)
    xy=[inp['depot'][0].tolist()]+inp['loc'][0].tolist()
    ends=[v[1] for v in inp['time_windows'][0].tolist()]
    seq=[]
    while not state.all_finished():
        if len(seq)>3*(2*n+2): raise RuntimeError('max_steps')
        m=state.get_mask().clone()
        start=int(state.prev_a.item())
        remaining=[k for k,z in enumerate(m[0,0].tolist()) if not z and 1<=k<=2*n]
        if policy=='TW':remaining.sort(key=lambda k:(ends[k-1], math.dist(xy[start],xy[k]),k))
        elif policy=='NN':remaining.sort(key=lambda k:(math.dist(xy[start],xy[k]),k))
        else:raise ValueError(policy)
        for k in remaining+[0,2*n+1]:
            if m[0,0,k]:continue
            if state._hard4_certify_one(0,k,m):break
            m[0,0,k]=True
        else:raise RuntimeError('no certified option')
        if k in (0,2*n+1):m=state._hard4_materialize_full(m,[0])
        seq.append(k)
        record(k)
        state=state.update(torch.tensor([k]),current_mask=m)
    return seq

