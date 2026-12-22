"""Paired passenger pickup-window scenarios; no regeneration or label drift.

Designed before this sensitivity is evaluated. Primary-confirmation data reused
for paired response estimation, explicitly not a new held-out training study.
"""
from pathlib import Path
import sys,json,hashlib,copy,difflib,time
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/hard4_confirmation_20261106'))
from common import *
P=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
 parent=ROOT/'experiments/hard4_confirmation_20261106/confirmation_v1';mainplan=json.loads((parent/'plan.json').read_text());source=Path(mainplan['scenario']);assert sha(source)==mainplan['scenario_sha256']
 for name,digest in mainplan['source_sha256'].items():assert sha(ROOT/name)==digest,name
 out=P/'window_v1';out.mkdir(exist_ok=False)
 # The only executable difference is checkpoint-list filtering. The complete
 # original audit, inference, mask, timing and cost code is preserved verbatim.
 ancestor=ROOT/'experiments/hard4_confirmation_20261106/evaluate_neural.py';original=ancestor.read_text()
 anchor=" model_specs=json.loads((ROOT/'experiments/paper_delivery_20261104/confirmation_v1/plan.json').read_text())['models']"
 assert original.count(anchor)==1
 derived=original.replace(anchor,anchor+"\n model_specs=[spec for spec in model_specs if spec['policy']=='learned']")
 dest=P/'evaluate_learned.py'
 if dest.exists():assert dest.read_text()==derived
 else:dest.write_text(derived)
 (out/'entry_filter.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),derived.splitlines(True),fromfile=str(ancestor),tofile=str(dest))))
 models=[m for m in mainplan['models'] if m['policy']=='learned'];assert len(models)==3
 sources=dict(mainplan['source_sha256'])
 for f in [Path(__file__),dest,P/'evaluate_lns.py']:sources[str(f.relative_to(ROOT))]=sha(f)
 protocol=dict(scope='paired fixed-policy passenger-window response under hard4; 32 existing confirmation base instances, three frozen learned checkpoints; same-request single-factor analysis, not new training or independent sensitivity holdout',created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),base_scenario=str(source),base_sha256=sha(source),multipliers=[.5,1.,1.5],selection_reason='same 0.5/1.5 endpoints as earlier study, chosen before hard4 sensitivity outputs; no new factor tuning on response',samples=32,models=models,base_outputs_reused=dict(neural=str(parent/'neural'),LNS=str(parent/'baselines'),LNS_seed=1234),neural_entry_parent_sha256=sha(ancestor),neural_entry_executable_delta='one filter retaining learned checkpoints only; original masks, audit, timing and cost unchanged',source_sha256=sources,planned_evaluations=dict(additional_neural=192,additional_LNS=64,reused_base_learned=96,reused_base_LNS=32),resource_budget=dict(neural_timeout_per_endpoint=1800,lns_timeout_per_endpoint=1800,total_requested_timeout_upper_bound=7200,expected_cpu_minutes=30,no_GPU=True,no_retraining=True),statistics='32 paired instance IDs; all three training-seed differences separately; conditional instance bootstrap, no independent-request pseudoreplication; LNS response reference uses fixed search seed1234 and is not exact optimum',endpoints=[])
 (out/'protocol_before_scenario_changes.json').write_text(json.dumps(protocol,indent=2))
 base=torch.load(source,map_location='cpu',weights_only=False);changes=[]
 for factor,label in [(.5,'tw05'),(1.5,'tw15')]:
  bundle=copy.deepcopy(base);counts=[]
  for i,(old,new) in enumerate(zip(base['data'],bundle['data'])):
   n=len(old['loc'])//2;assert n==50;mask=old['node_type'][:n]==1;width=old['time_windows'][:n,1]-old['time_windows'][:n,0]
   expected=old['time_windows'].clone();expected[:n,1][mask]=torch.minimum(old['time_windows'][:n,0][mask]+factor*width[mask],torch.full_like(width[mask],Config.OPERATION_END))
   new['time_windows']=expected
   for key in old:
    if key!='time_windows':assert torch.equal(new[key],old[key]) if hasattr(old[key],'shape') else new[key]==old[key],(i,key)
   assert torch.equal(new['time_windows'][:,0],old['time_windows'][:,0]) and torch.equal(new['time_windows'][n:],old['time_windows'][n:])
   assert torch.equal(new['time_windows'][:n][~mask],old['time_windows'][:n][~mask])
   diff=new['time_windows'][:n,1]-old['time_windows'][:n,1]
   assert bool((diff[mask]<=0).all()) if factor<1 else bool((diff[mask]>=0).all())
   count=int((diff.abs()>1e-7).sum());assert count>0;counts.append(count)
  bundle['meta'].update(pickup_window_multiplier=factor,pairing='exact same base tensors except passenger pickup latest; starts, deliveries, cargo windows, roles, demands, locations identical',scope=protocol['scope'])
  scenario=out/f'{label}.pt';torch.save(bundle,scenario)
  endpoint=dict(scope=protocol['scope'],scenario=str(scenario.resolve()),scenario_sha256=sha(scenario),samples=32,models=models,source_sha256=sources,window_multiplier=factor,neural_timeout_seconds=1800,lns_timeout_seconds=1800)
  (out/f'{label}_plan.json').write_text(json.dumps(endpoint,indent=2));protocol['endpoints'].append(endpoint)
  changes.append(dict(factor=factor,changed_pickup_deadlines_per_instance=counts,total_changed=sum(counts),non_window_fields_identical=True,pickup_earliest_delivery_and_cargo_windows_identical=True))
 (out/'PARAMETER_EFFECT_CHECK.json').write_text(json.dumps(dict(status='passed',rows=changes,scope='data-level parameter activation and paired identity, not inference results or causal mechanism proof'),indent=2))
 (out/'protocol.json').write_text(json.dumps(protocol,indent=2));(out/'STATUS.json').write_text(json.dumps(dict(status='prepared_not_started',reason='main comparison running; execute sequentially after completion'),indent=2))
 print('PREPARED paired window endpoints:',[(r['factor'],r['total_changed']) for r in changes],'; no inference launched',flush=True)
if __name__=='__main__':main()
