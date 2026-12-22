"""Audit known frozen base-order identities without inspecting outcomes."""
import hashlib,json
from pathlib import Path
import torch
P=Path(__file__).resolve().parent;A=P.parents[1]/'experiments/evaluation_alignment_20261103'
def identities(path):
 bundle=torch.load(path,map_location='cpu',weights_only=False);result=[]
 for sample in bundle['data']:
  h=hashlib.sha256()
  for key in ('loc','depot','node_type','demand_passenger','demand_cargo'):
   value=sample[key].detach().cpu().contiguous();h.update(key.encode());h.update(str((value.dtype,tuple(value.shape))).encode());h.update(value.numpy().tobytes())
  result.append(h.hexdigest())
 return result
paths=dict(confirmation=P/'confirmation_n50_seed803219.pt',development=P/'development_n50_seed614729.pt',reference=P/'reference_n50_seed917531.pt',smoke=A/'scenarios/preflight_n50_seed617503.pt',window_low=P/'confirmation_window_0.5_seed991843.pt',window_high=P/'confirmation_window_1.5_seed991843.pt')
ids={name:identities(path) for name,path in paths.items()};assert len(ids['confirmation'])==len(set(ids['confirmation']))==32
overlaps={name:len(set(ids['confirmation'])&set(values)) for name,values in ids.items() if name!='confirmation'}
assert all(n==0 for n in overlaps.values()) and ids['window_low']==ids['window_high']
report=dict(status='passed',identity_fields=['loc','depot','node_type','demand_passenger','demand_cargo'],confirmation_unique=32,overlap_with_known_frozen_sets=overlaps,paired_window_base_orders_equal=True,source_sha256={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()},scope='known local frozen sets only; no claim of exhaustive comparison to all historical/on-the-fly training examples')
(P/'DATA_SPLIT_AUDIT.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
