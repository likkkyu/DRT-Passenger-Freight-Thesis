from pathlib import Path
import torch,hashlib
from collections import Counter
D=Path(__file__).resolve().parent
r=D.parent/'shenzhen_real_road_20261112'
seen=set()
def get(path):
 v=torch.load(path,map_location='cpu',weights_only=True)['data']
 ids={tuple(sorted(s['road_node_ids'].tolist())) for s in v}
 print(path.name,len(v),len(ids),len(ids&seen))
 assert len(v)==len(ids)
 return ids
for p in [r/'road_native_training_pool_v3_merged_n512.pt',r/'road_native_formal_test_v1_seed2026111401_n128.pt',D.parent/'wtc_fair_20261214/new.pt',D.parent/'sz_drl_bridge_20261217/sample.pt',D.parent/'sz_confirm_20261218/sample.pt']:
 seen.update(get(p))
assert not get(D/'sample.pt')&seen
print('Unordered endpoint-set comparison completed.')
