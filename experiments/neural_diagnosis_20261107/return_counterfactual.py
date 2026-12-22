"""Can the final 1-3 requests be completed before the recorded return?

This is a development counterfactual, not a changed policy benchmark. Check the
physical suffix, then actual v3 masks, and compare a generic insertion repair
applied both to neural and strict-insertion plans.
"""
from replay import ROOT,torch,Config,KW,State,SNAP,sample_to_batch,admission
from pathlib import Path
import sys,json,time,random,signal
sys.path.insert(0,str(ROOT/'experiments/mip_scip_20261106'))
from scip_selective import scalar_cost,audit_config,parameters
from route_audit import audit
sys.path.insert(0,str(ROOT/'experiments/hard4_lns_20261106'))
from route_engine import RouteEngine,split_actions
from search import repair,SearchTimeout
P=Path(__file__).resolve().parent


def finish_all(prob,position):
 remaining=[i for i,x in enumerate(position.status) if x==0]
 opened=[i for i,x in enumerate(position.status) if x==1]
 if not remaining and not opened:return (0,) if prob.step(position,0) is not None else None
 for node in [i+prob.n+1 for i in opened]+[i+1 for i in remaining]:
  after=prob.step(position,node)
  if after is None:continue
  tail=finish_all(prob,after)
  if tail is not None:return (node,)+tail
 return None


def repaired(sample,actions,c,profile):
 engine=RouteEngine(sample,c,profile);routes=split_actions(actions,50);assigned={i for r in routes for i in r if i<=50};pool=set(range(1,51))-assigned
 start=time.monotonic()
 try:result=repair(engine,routes,pool,random.Random(1234),start+1.,regret=True);partial=False
 except SearchTimeout:result=routes;partial=True
 a=engine.actions(result);checked=audit(sample,a,audit_config(c,50,9));assert not checked['violations'] and not checked['unfulfilled']
 assert {i for r in result for i in r if i<=50}>=assigned
 return dict(actions=a,audit=checked,cost=engine.cost(result),seconds=time.monotonic()-start,partial_repair_discarded=partial)


def main():
 out=P/'return_counterfactual_v1';out.mkdir(exist_ok=False);started=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('90s development counterfactual limit')));signal.alarm(90)
 data=torch.load(ROOT/'experiments/paper_delivery_20261104/development_n50_seed614729.pt',weights_only=False)['data'];profile=json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text());Config.set_normalization_profile(50,profile);c=parameters(Config)
 rows=[];report=dict(status='running',scope='fixed first two development instances; counterfactual final-trip continuation and generic repair; not held-out performance, no trained weights changed',rows=rows)
 def save():report['seconds']=time.monotonic()-started;(out/'report.json').write_text(json.dumps(report,indent=2))
 try:
  for seed in [1234,4321,8765]:
   for policy in ['learned','service_first']:
    label=f'{policy}_{seed}';old=json.loads((ROOT/'experiments/hard4_admission_20261106/dev4_v1'/f'{label}.json').read_text())['rows']
    for idx in [0,1]:
     admission.clear();state=State.initialize(sample_to_batch(data[idx]),**KW);events=[];blank=torch.zeros((1,1,102),dtype=torch.bool)
     for step,node in enumerate(old[idx]['actions']):
      if bool(state.all_finished()):assert node==0;continue
      mask=blank
      if node==0 and int(state.prev_a[0])!=0:
       mask=state.get_mask();prob=admission.Problem(state,0);snap=prob.capture(state,0);left=snap.status.count(0)
       if 0<left<4:
        suffix=finish_all(prob,snap);entry=dict(step=step,remaining=left,physical_full_suffix=suffix,available_real_nodes=(~mask[0,0,1:101]).nonzero().flatten().add(1).tolist())
        if suffix:
         candidate=old[idx]['actions'][:step]+list(suffix);a=audit(data[idx],candidate,audit_config(c,50,9));assert not a['violations'] and not a['unfulfilled']
         current=state;legal=True
         for choice in suffix:
          m=current.get_mask()
          if bool(m[0,0,choice]):legal=False;break
          current=current.update(torch.tensor([choice]),current_mask=m)
         entry.update(counterfactual_actions=candidate,audit=a,cost=scalar_cost(data[idx],candidate,c,profile),v3_suffix_followable=legal)
        events.append(entry)
      # Only return's deadlock field depends on the mask. For a previously
      # audited fixed real/reject action update, all physical fields and the
      # deterministic reject ID are independent of other mask bits.
      state=state.update(torch.tensor([node]),current_mask=mask)
     improved=repaired(data[idx],old[idx]['actions'],c,profile)
     rows.append(dict(model=label,instance=idx,original_completed=old[idx]['audit']['completed'],return_events=events,generic_pair_insertion=improved));save();print('COUNTERFACTUAL',label,idx,'original',old[idx]['audit']['completed'],'append_feasible',sum(e['physical_full_suffix'] is not None for e in events),'post_insert',improved['audit']['completed'],flush=True)
  baseline=[]
  for idx in [0,1]:
   original=json.loads((ROOT/'experiments/hard4_lns_20261106/development_v2'/f'initial_{idx}.json').read_text());result=repaired(data[idx],original['actions'],c,profile);baseline.append(dict(instance=idx,original_completed=original['audit']['completed'],generic_pair_insertion=result))
  report.update(status='passed',strict_insertion_same_repair_control=baseline)
 except BaseException as exc:report.update(status='failed',error=repr(exc));raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
