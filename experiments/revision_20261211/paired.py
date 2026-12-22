"""Run with python paired.py worker_index worker_count, indices start at zero."""
from pathlib import Path
import json,random,sys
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
    self.commitment_diagnostics=not stochastic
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
    return True

DynamicSimulator._decision_epoch=epoch
BudgetedDynamicSimulator._decision_epoch=start
BudgetedDynamicSimulator._guard_candidate=screen
worker,count=map(int,sys.argv[1:])
for stochastic in (False,True):
    base=src/('dynamic_stochastic_epoch_formal_20261128' if stochastic else 'dynamic_equal_epoch_budget_20261127')
    prot=json.loads((base/'protocol.json').read_text())
    assert sha(base/'cases.pt')==prot['case_bundle_sha256' if stochastic else 'paired_case_sha256']
    samples,_=fingerprints(base/'cases.pt')
    for i,s in enumerate(samples):
        stem='scenario' if stochastic else 'synthetic'
        data=json.loads((base/f'{stem}_{i:03}.json').read_text())
        rel,dead=({int(k):v for k,v in data[n].items()} for n in ('releases','deadlines'))
        types=s['node_type'][:50].tolist()
        for rep in range(30 if stochastic else 1):
            idx=i*30+rep if stochastic else i
            dst=out/f'{stem}_{i}_{rep}.json'
            if idx%count!=worker or dst.exists():continue
            arms=[(label,g) for label in ['D1-SP','D2-SP'] for g in ([False] if stochastic else [False,True])]
            random.Random(26121100+idx).shuffle(arms)
            starts=[];records=[];results={}
            for label,protected in arms:
                field=LognormalTravelField(28112832+i,rep,.2,.5,30) if stochastic else None
                filtered=set()
                r=run_case(s,ThresholdEngine(s,C,PROFILE,4,vehicles=9),5,4,rel,dead,label,.05,traffic_field=field)
                if not stochastic:
                    promises=records[-1]
                    assert len(promises)==r['completed']
                    r['promises']=promises
                    r['filtered_passengers']=sorted(filtered)
                    shifts={ev['node']:ev['start']-promises[ev['node']]['pickup_start'] for ev in r['log'] if ev['event']=='service' and ev['node']<=50 and types[ev['node']-1]==1}
                    assert not protected or max(shifts.values())<=5.006001
                    r['shifts']=shifts
                results[label+('-5' if protected else '')]=r
            assert len(starts)==len(arms) and all(x==starts[0] for x in starts)
            tmp=dst.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(initial=starts[0],results=results,rel=rel,types=types)))
            tmp.replace(dst)
            print(dst.name,flush=True)
