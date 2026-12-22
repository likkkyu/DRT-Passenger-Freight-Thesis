"""Run with python paired.py worker_index worker_count, indices start at zero."""
from pathlib import Path
import json,random,sys
from reserve_filter import stress
from collections import Counter
out=Path(__file__).resolve().parent
src=out.parents[1]/'thesis_research_20261107'
sys.path.insert(0,str(src))
from run_dynamic_stochastic_epoch import torch,run_case,sha,C,PROFILE,ThresholdEngine,fingerprints,LognormalTravelField
from dynamic_epoch_budget import BudgetedDynamicSimulator
from dynamic_events import DynamicSimulator
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
timed=BudgetedDynamicSimulator._decision_epoch
decision=DynamicSimulator._decision_epoch

def epoch(self,now):
    self.commitment_diagnostics=True
    try:
        decision(self,now)
    finally:
        self.commitment_diagnostics=False

def start(self,now):
    if now==0:
        epoch(self,now)
        starts.append([list(v.remaining) for v in self.vehicles.values()])
        records.append(self.service_promises)
    else:
        timed(self,now)

def screen(self,now,vehicle,cert,source,route):
    if protected:
        for node,t in zip(cert.nodes,cert.starts):
            if node<=50 and types[node-1]==1 and node in self.service_promises:
                if t > self.service_promises[node]['pickup_start']+5.006:
                    filtered.add(node)
                    return False
    if source=="active_candidates":
        why=stress(self,now,vehicle,cert,alpha/100)
        assert why=='ok',why
        audit[why]+=1
        if why!='ok':return False
    return True

DynamicSimulator._decision_epoch=epoch
BudgetedDynamicSimulator._decision_epoch=start
BudgetedDynamicSimulator._guard_candidate=screen
worker,count=map(int,sys.argv[1:])
stochastic=True
base=src/'dynamic_equal_epoch_budget_20261127'
prot=json.loads((base/'protocol.json').read_text())
assert sha(base/'cases.pt')==prot['paired_case_sha256']
samples,_=fingerprints(base/'cases.pt')
assert len(samples)==32
import gzip,os
for rep in range(int(os.getenv('REPS',30))):
 for i,s in enumerate(samples):
    if (i+32*rep)%count!=worker:continue
    if i>=4: continue
    data=json.loads((base/f'synthetic_{i:03}.json').read_text())
    rel,dead=({int(k):v for k,v in data[n].items()} for n in ('releases','deadlines'))
    types=s['node_type'][:50].tolist()
    old=json.loads((out.parent/'ch5_stability_20261211'/f'synthetic_{i}_0.json').read_text())
    for cv in [20]:
        dst=out/'raw'/f'test_{i}_{rep}_{cv}.json.gz'
        if dst.exists():continue
        arms=[0]
        random.Random(26121100+32*rep+i).shuffle(arms)
        starts=[];records=[];results={}
        for alpha in arms:
            label,protected='D2-SP',True
            audit=Counter()
            field=LognormalTravelField(26121100+i,rep,cv/100,.5,30)
            filtered=set()
            r=run_case(s,ThresholdEngine(s,C,PROFILE,4,vehicles=9),5,4,rel,dead,label,.05,traffic_field=field)
            promises=records[-1]
            assert len(promises)==r['completed'] and starts[-1]==old['initial']
            r['promises']=promises
            r['filtered_passengers']=sorted(filtered)
            r['stress']=dict(audit)
            results['R'+str(alpha)]=r
        tmp=dst.with_suffix('.tmp')
        with gzip.open(tmp,'wt',compresslevel=2) as f:json.dump(dict(scene=i,repeat=rep,cv=cv,deadlines=dead,initial=starts[0],results=results,rel=rel,types=types),f)
        tmp.replace(dst)
        print(dst.name,audit,flush=True)
