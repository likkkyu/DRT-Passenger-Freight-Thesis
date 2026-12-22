"""Isolated cost-v4/guard-v1 evaluator restoring checkpoint normalization."""
import json,runpy,sys
from pathlib import Path
P=Path(__file__).resolve().parent;SNAP=P/'snapshot'
sys.path.insert(0,str(SNAP))
sys.path.insert(0,str(SNAP/'experiments/reject_ablation_20261029'))
sys.path.insert(0,str(SNAP/'experiments/sensitivity_20261030'))
from timing_candidate import install
from completion_guard import install as install_guard,STATS,VERSION
install();install_guard()
import evaluate_v3
from problem_mcvrptw_v2 import Config
original=evaluate_v3.evaluate_model.build_model_from_checkpoint
profile_record={}
def build(checkpoint,*a,**kw):
 if checkpoint.get('args',{}).get('cost_semantics_version')!=4:raise ValueError('Requires cost version 4')
 profile=checkpoint.get('normalization_profile')
 if not isinstance(profile,dict) or profile.get('graph_size')!=50:raise ValueError('Missing N50 normalization')
 expected=json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text())
 if profile!=expected:raise ValueError('Checkpoint normalization differs from frozen common profile')
 effective=Config.set_normalization_profile(50,profile)
 if effective!=profile:raise ValueError('Profile changed during restore')
 profile_record.update(profile=profile,source='checkpoint.normalization_profile',verified_against_frozen_profile=True)
 return original(checkpoint,*a,**kw)
evaluate_v3.evaluate_model.build_model_from_checkpoint=build
out=Path(sys.argv[sys.argv.index('--output-dir')+1])
try:runpy.run_path(str(SNAP/'experiments/sensitivity_20261030/evaluate.py'),run_name='__main__')
finally:
 if out.exists():
  (out/'normalization_restore.json').write_text(json.dumps(profile_record,indent=2))
  (out/'completion_guard.json').write_text(json.dumps(dict(version=VERSION,**STATS),indent=2))
