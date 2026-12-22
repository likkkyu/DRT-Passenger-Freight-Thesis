"""Physical-only certificate boundaries, same hard business constraints.

Different legacy-mask choices are allowed, never different physical constraints.
"""
from replay import ROOT,torch,Config,KW,State,SNAP,sample_to_batch,admission
from pathlib import Path
import sys,json,signal,time
from physical_guard_fast import install,clear,STATS
import physical_guard_fast as fast
fast.AUDIT_MASKS=True
from route_audit import audit
sys.path.insert(0,str(ROOT/'experiments/hard4_speed_20261106'))
from validate_optimized import toy
P=Path(__file__).resolve().parent


def main():
 out=P/'fast_boundary_validation_v1';out.mkdir(exist_ok=False);started=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('180s physical-guard validation')));signal.alarm(180);install();rows=[]
 cases=[('tight_four',toy(4),4),('late_four',toy(4,start=14.),4),('only_three_decline',toy(3),0),('two_plus_two_cannot_dispatch',toy(4,split=True),0),('eight_two_trips',toy(8,split=True),8),('capacity_impossible',toy(4,passenger=True,demand=1.1),0)]
 try:
  for name,s,expected in cases:
   clear();n=len(s['loc'])//2;state=State.initialize(sample_to_batch(s),**KW);actions=[]
   for step in range(4*n+20):
    if bool(state.all_finished()):break
    mask=state.get_mask();available=(~mask[0,0]).nonzero().flatten().tolist();real=[node for node in available if 1<=node<=2*n];node=real[-1] if real else 0 if 0 in available else 2*n+1
    actions.append(node);state=state.update(torch.tensor([node]),current_mask=mask)
   assert bool(state.all_finished()),name
   cfg=dict(start=10.,end=16.,area=10.,speed=25.,trip=3.,service=.05,min_dispatch=4,hard_cargo=True,ride=70/60,excess=.5,max_open=6,vehicles=max(1,(n+5)//6))
   a=audit(s,actions,cfg);assert not a['violations'] and not a['unfulfilled'] and a['completed']==expected,(name,a,actions)
   rows.append(dict(case=name,actions=actions,audit=a,stats=dict(STATS)));print('PASS fast physical v5',name,a['completed'],flush=True)
  from torch.utils.data import default_collate
  clear();state=State.initialize(default_collate([toy(4),toy(4,start=14.)]),**KW);mask=state.get_mask();assert bool((~mask[0,0,1:5]).any()) and bool((~mask[1,0,1:5]).any())
  result=dict(version=5,status='passed',scope='physical-certificate prototype, six structural boundary cases and two-row initial mask, no arbitrary-input completeness claim',rows=rows,mixed_rows=True,seconds=time.monotonic()-started)
  (out/'report.json').write_text(json.dumps(result,indent=2))
 finally:signal.alarm(0)
if __name__=='__main__':main()
