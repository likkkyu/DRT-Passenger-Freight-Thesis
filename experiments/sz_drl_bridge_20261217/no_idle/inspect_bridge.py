from pathlib import Path
import sys, json, math, time
D=Path(__file__).resolve().parent
E=D.parent.parent
sys.path.insert(0,str(E/'sz_replan_20261212'))
import common as c
from run import subset_sample, make_start, solve, audit_routes
from equal_time import Config, build_model, MODEL_KEYS, STATE_KWARGS, default_collate, MCVRPPDTW, split_actions
torch=c.torch
lock=c.read(c.DEFAULT_POOL.parent/'road_native_model_lock_v1.json')
def models():
 out={}
 for row in lock['models']:
  path=E.parent/row['checkpoint']
  assert c.digest(path)==row['checkpoint_sha256']
  ck=torch.load(path,map_location='cpu',weights_only=False)
  m=build_model(ck)
  m.load_state_dict(ck['model_state_dict'],strict=True)
  m.eval(); m.set_decode_type("greedy")
  out[str(row['initial_model_seed'])]=m
 return out
if __name__=="__main__":
 s=c.pool[0];keep=[j for j in range(50) if s['node_type'][j]==1]
 sub=subset_sample(s,keep);n=len(keep)
 ix=[0]+[j+1 for j in keep]+[j+51 for j in keep]
 for k in ['pd_pair_mask','pickup_delivery_pairs','node_type']:
  print(k,s[k].shape,s[k].sum(),sub[k].shape,sub[k].sum(),s[k].flatten()[:6])
 print('matches',torch.equal(s['pd_pair_mask'][ix][:,ix],sub['pd_pair_mask']))
 print(c.p['config'],n,Config.HARD_VEHICLE_LIMIT,Config.DEFAULT_NUM_VEHICLE_RATIO)
 print(models().keys())
# Only in this isolated process. Compare archived weights without retraining.
sys.path.insert(0,str(E/'reject_ablation_20261029'))
from depot_noop import install
install()
