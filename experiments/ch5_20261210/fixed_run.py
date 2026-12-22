from pathlib import Path
import sys,random,json,torch
out=Path(__file__).resolve().parent
src=out.parents[1]/'thesis_research_20261107'
sys.path.insert(0,str(src))
from run_dynamic_budget_threshold import run_case,sha
from paired_fleet_study import C,PROFILE
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints
torch.set_num_threads(1)
base=src/'dynamic_equal_epoch_budget_20261127'
assert sha(base/'cases.pt')==json.loads((base/'protocol.json').read_text())['paired_case_sha256']
from dynamic_epoch_budget import BudgetedDynamicSimulator
from dynamic_events import DynamicSimulator
normal=BudgetedDynamicSimulator._decision_epoch
def fixed_start(self,now):
 if now==0:
  DynamicSimulator._decision_epoch(self,now)
  self.frozen_start=[list(v.remaining) for v in self.vehicles.values()]
  starts.append(self.frozen_start)
 else:normal(self,now)
BudgetedDynamicSimulator._decision_epoch=fixed_start
samples,_=fingerprints(base/'cases.pt')
for i,s in enumerate(samples):
 data=json.loads((base/f'synthetic_{i:03}.json').read_text())
 rel,dead=({int(k):v for k,v in data[n].items()} for n in ('releases','deadlines'))
 labels=['D0','D1-SP','D2-SP']
 random.Random(261210+i).shuffle(labels)
 results={};starts=[]
 for label in labels:
  results[label]=run_case(s,ThresholdEngine(s,C,PROFILE,4,vehicles=9),5,4,rel,dead,label,.05)
 assert len(starts)==3 and starts[0]==starts[1]==starts[2]
 (out/f'fixed{i}.json').write_text(json.dumps(dict(initial=starts[0],results=results,rel=rel,types=s['node_type'][:50].tolist())))
