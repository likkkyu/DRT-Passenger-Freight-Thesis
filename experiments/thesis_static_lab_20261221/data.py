import sys,hashlib,json
from pathlib import Path
import torch
D=Path(__file__).resolve().parent
E=D.parent
C=E/'drl_canonical_audit_20261115'
sys.path.insert(0,str(C))
import audit_common as ac
from problem_mcvrptw_v2 import MCVRPPDTWDataset,calibrate_normalization,Config
from evaluate_lazy_v4_canonical import install_lazy_patches
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):
 with p.open('x') as f:json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False)
def read(p):return json.loads(p.read_text())
def fp(x):
 return hashlib.sha256(b''.join(x[k].numpy().tobytes() for k in ['depot','loc','time_windows','node_type','demand_passenger','demand_cargo'])).hexdigest()
if __name__=='__main__':
 install_lazy_patches()
 folder=D/'data'
 folder.mkdir()
 specs=dict(calibration=256,train=256,dev=16,validation=32,test=64,warm=2)
 seen=set()
 meta={}
 for i,(name,n) in enumerate(specs.items()):
  seed=261221510+i
  rows=MCVRPPDTWDataset(num_samples=n,graph_size=50,seed=seed).data
  ids=list(map(fp,rows))
  assert len(set(ids))==n and not seen.intersection(ids)
  seen.update(ids)
  path=folder/(name+'.pt')
  torch.save(rows,path)
  meta[name]=dict(seed=seed,n=n,ids=ids,sha=sha(path))
  print(name,n,flush=True)
 dump(folder/'manifest.json',meta)
 calibrate_normalization(50,seed=meta['calibration']['seed'],output_path=str(folder/'profile.json'))
 print(read(folder/'profile.json'))
