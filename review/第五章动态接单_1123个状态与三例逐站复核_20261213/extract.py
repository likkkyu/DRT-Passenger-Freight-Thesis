from pathlib import Path
import sys,json,gzip,hashlib
out=Path(__file__).resolve().parent
src=Path('thesis_research_20261107').resolve()
sys.path.insert(0,str(src))
from paired_fleet_study import C,PROFILE
from threshold_model import ThresholdEngine
from verify_paired_fleet import fingerprints
from verify_dynamic_local_exact_coverage import clean_legacy_completed,structural_signature,delivery_history
from dynamic_suffix import OnboardOrder,VehicleState,SuffixPlan,insertion_options,relocate_one_pair_options,resequence_options_small
srcd=src/'dynamic_local_exact_coverage_v1'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def lines(k):return list(map(json.loads,(srcd/k).read_bytes().splitlines()))
summary=read(srcd/'summary.json')
files=[srcd/p for p in ['cases.pt','local_rows.jsonl','trajectories.jsonl','protocol.json']]
for f in files:assert sha(f)==summary[f.stem+'_sha256']
arc=src/'dynamic_local_exact_primary_20261204.json'
provenance={str(f.relative_to(src.parent)):sha(f) for f in files+[arc,srcd/'summary.json']+[src/(k+'.py') for k in ['dynamic_suffix','dynamic_travel','threshold_model','paired_fleet_study','verify_dynamic_local_exact_coverage','verify_paired_fleet']]}
samples,_=fingerprints(srcd/'cases.pt')
history=delivery_history(lines('trajectories.jsonl'),50)
rows=lines('local_rows.jsonl')
changed=[(r['instance'],r['snapshot']) for r in rows if clean_legacy_completed(r,history)]
states=list({structural_signature(r):r for r in rows}.values())
assert (len(rows),len(changed),len(states))==(5997,11,1123)
engines=[ThresholdEngine(sample,C,PROFILE,4,vehicles=9) for sample in samples]
print('C',C,flush=True)
env=[]
for e in engines:
 env.append(dict(distance=e.distance,**{k:e.s[k] for k in ['node_type','demand_passenger','demand_cargo','time_windows']}))
def plain(x):return x.tolist() if hasattr(x,'tolist') else str(x)
def write(name,x):
 (out/name).write_bytes(gzip.compress(json.dumps(x,default=plain,separators=(',',':')).encode(),mtime=0))
write('logs.gz',lines('trajectories.jsonl'))
write('cases.gz',dict(env=env,states=states,changed=changed))
(out/'source.json').write_text(json.dumps(provenance,indent=2))
checks=[]
for i,r in enumerate(states):
 s=r['state'];e=engines[r['instance']]
 state=VehicleState(r['vehicle'],s['node'],s['ready_time'],s['trip_departure'],s['passenger_load'],s['cargo_load'],tuple(OnboardOrder(**a) for a in s['onboard']),tuple(s['completed']),tuple(s['required']))
 q=SuffixPlan(None,None,tuple(s['primary_flexible']));order=r['new_order']
 a,b,c=[fn(e,state,q,order)for fn in [insertion_options,relocate_one_pair_options,resequence_options_small]]
 assert len(c)==r['enumeration']['exact_feasible_options']
 assert {v[2] for v in a}<={v[2] for v in b}<={v[2]for v in c}
 checks.append([[list(item[2]) for item in opts]for opts in [a,b,c]])
 if i%200==0:print(i,flush=True)
print([sum(bool(r[k])for r in checks)for k in range(3)])
write('expected.gz',checks)
