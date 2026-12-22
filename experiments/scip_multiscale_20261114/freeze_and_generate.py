"""Freeze a formal protocol, then generate unseen common scenarios exactly once."""
from common import *
import argparse, platform, time

P=Path(__file__).resolve().parent
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);ap.add_argument('--samples-per-size',type=int,required=True);ap.add_argument('--scip-seconds',type=int,required=True);ap.add_argument('--seed-base',type=int,default=2026111500);ap.add_argument('--approved',action='store_true');a=ap.parse_args()
 if not a.approved:raise ValueError('Refuse formal data generation without explicit approved protocol flag')
 if a.samples_per_size<2 or a.scip_seconds<=0:raise ValueError('Invalid formal budget')
 out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=False)
 models={str(n):checkpoint_record(n) for n in SIZES}
 source_files=[]
 for folder in [P,ROOT/'experiments/mip_scip_20261106',ROOT/'experiments/dispatch_clock_fix_20261106',ROOT/'experiments/hard4_speed_20261106',ROOT/'experiments/min_dispatch_hard_20261106',ROOT/'experiments/hard4_lns_20261106']:
  source_files.extend(folder.glob('*.py'))
 source_sha={str(f.relative_to(ROOT)):sha256(f) for f in sorted(set(source_files)) if '__pycache__' not in str(f)}
 plan=dict(status='frozen_before_generation',created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),scope='formal paired frozen-policy DRL versus deterministic insertion-warm-started SCIP on unseen Euclidean instances',sizes=list(SIZES),samples_per_size=a.samples_per_size,scip_seconds=a.scip_seconds,scip_threads=1,scip_seed=1234,scip_feasibility_tolerance=1e-4,hard_minimum_completed_orders_per_trip=4,cost_semantics_version=4,checkpoint_registry=models,seed_base=a.seed_base,scenarios={},source_sha256=source_sha,host_at_freeze=platform.platform(),statistics='instance is unit; paired within size; evaluation instances are not training replicates; paired bootstrap 95% CI; no outcome-based exclusions',timing='DRL inference, insertion, MILP build, MILP solve and audit separately; hardware disclosed; SCIP end-to-end includes insertion+build+solve',stopping_rule='fixed sample count and fixed per-instance solve time; audit failure stops shard and preserves evidence')
 (out/'selection_before_generation.json').write_text(json.dumps(plan,indent=2))
 sys.path.insert(0,str(ROOT/'experiments/sensitivity_20261030'));from scenarios import make,save
 for n in SIZES:
  seed=a.seed_base+n;path=out/f'common_n{n}_seed{seed}.pt';save(make(n=n,samples=a.samples_per_size,seed=seed,ratio=None,tw=1.,excess=1.),path)
  plan['scenarios'][str(n)]={'path':str(path),'sha256':sha256(path),'seed':seed,'samples':a.samples_per_size}
 plan['status']='prepared_not_evaluated';(out/'plan.json').write_text(json.dumps(plan,indent=2));(out/'STATUS.json').write_text(json.dumps({'status':'prepared','DRL':'not_started','SCIP':'not_started','analysis':'not_started'},indent=2))
 print('FROZEN AND GENERATED',out,flush=True)
if __name__=='__main__':main()

