"""Outcome-independent first-four subset of the existing development seed."""
import hashlib,json,sys
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
sys.path.insert(0,str(ROOT/'experiments/dispatch_clock_fix_20261106'))
from bootstrap import torch
parent=P.parent/'dispatch_clock_fix_20261106/development_n50_seed660611.pt';dest=P/'followup_dev4_seed660611.pt'
if dest.exists():raise FileExistsError(dest)
b=torch.load(parent,map_location='cpu',weights_only=False);b['data']=b['data'][:4];b['meta'].update(samples=4,scope='first four IDs of existing development seed, chosen for bounded CPU follow-up; not new untouched confirmation')
torch.save(b,dest)
plan=dict(scope=b['meta']['scope'],indices=[0,1,2,3],parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),scenario_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),all_six_checkpoints=True,weights_unchanged=True,batch_size=4,search_nodes_per_candidate=2000,hard_minimum=4,source_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (P/'admission.py',P/'eval_admission.py')})
(P/'FOLLOWUP_PLAN.json').write_text(json.dumps(plan,indent=2));print('Prepared fixed development follow-up; no outcome-based selection')
