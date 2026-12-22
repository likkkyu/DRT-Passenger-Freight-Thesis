"""Evaluate one frozen DRL checkpoint on one formal size, batch one."""
from common import *
import argparse, gc, platform, signal, time, traceback
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--size',type=int,choices=SIZES,required=True);ap.add_argument('--start',type=int,default=0);ap.add_argument('--end',type=int);ap.add_argument('--output',required=True);ap.add_argument('--device',default='cpu');ap.add_argument('--timeout',type=int,default=21600);a=ap.parse_args()
 if a.timeout<=0:raise ValueError('Finite timeout required')
 plan=json.loads(Path(a.plan).read_text());n=a.size;spec=plan['checkpoint_registry'][str(n)];sc=plan['scenarios'][str(n)];scenario=Path(sc['path']);out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 if sha256(scenario)!=sc['sha256'] or sha256(ROOT/spec['path'])!=spec['sha256']:raise ValueError('Frozen input hash mismatch')
 signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('DRL evaluation timeout')));signal.alarm(a.timeout);started=time.monotonic()
 bundle=torch.load(scenario,map_location='cpu',weights_only=False);end=len(bundle['data']) if a.end is None else a.end
 if not 0<=a.start<end<=len(bundle['data']):raise ValueError('Invalid DRL shard')
 report=dict(status='running',method='frozen_historical_DRL_greedy',graph_size=n,start=a.start,end=end,device=a.device,host=platform.platform(),scenario_sha256=sc['sha256'],checkpoint=spec,rows=[])
 def save():report['wall_seconds']=time.monotonic()-started;(out/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  install_deployment_patches();from admission_targeted import clear as clear_admission,STATS as admission_stats;from completion_guard import STATS as guard_stats;from run_v3 import install_policy;from evaluate_model import build_model_from_checkpoint;from torch.utils.data import default_collate
  c,p=configure(n,bundle);device=torch.device(a.device);ckpt=torch.load(ROOT/spec['path'],map_location='cpu',weights_only=False);install_policy('learned');model=build_model_from_checkpoint(ckpt,device);model.load_state_dict(ckpt['model_state_dict']);model.eval();model.set_decode_type('greedy')
  for i in range(a.start,end):
   sample=bundle['data'][i]
   clear_admission()
   for key in guard_stats:guard_stats[key]=0
   batch=default_collate([sample]);batch={k:(v.to(device) if hasattr(v,'to') else v) for k,v in batch.items()}
   if device.type=='cuda':torch.cuda.synchronize(device)
   begin=time.monotonic()
   with torch.no_grad():model_objective,ll,pi=model(batch,return_pi=True,state_kwargs={'max_concurrent_open_orders':6,'min_orders_per_dispatch':4,'enable_delivery_viability':True,'enable_viability_fallback':False,'relax_pickup_commitment_trip_time':False})
   if device.type=='cuda':torch.cuda.synchronize(device)
   inference=time.monotonic()-begin
   if not torch.isfinite(model_objective).all() or not torch.isfinite(ll).all():raise RuntimeError('Non-finite DRL output')
   actions=pi[0].detach().cpu().tolist();begin=time.monotonic();checked=verify_actions(sample,actions,n,c,p);audit_seconds=time.monotonic()-begin
   if abs(float(model_objective[0])-checked['cost']['objective'])>.02:raise RuntimeError('Model objective differs from common independent scorer')
   row=dict(instance=i,actions=actions,model_objective=float(model_objective[0]),inference_seconds=inference,audit_seconds=audit_seconds,admission_stats=dict(admission_stats),guard_stats=dict(guard_stats),**checked);report['rows'].append(row);save();print('DRL',n,i+1,'/',end,'served',checked['audit']['completed'],'J',round(checked['cost']['objective'],4),'s',round(inference,3),flush=True)
  report['status']='completed'
 except BaseException as exc:report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()

