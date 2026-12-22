"""Shadow v5 masks and all physical one-step transitions against slow v4.

Uses all 24 already completed v4 development trajectories, without selecting
favorable outcomes. The state-update comparison is bit-exact, not tolerance-
based; final route audits are separately preserved in the source records.
"""
from replay import ROOT,torch,Config,KW,State,SNAP,sample_to_batch
from pathlib import Path
import json,time,signal
import physical_guard_fast as fast
P=Path(__file__).resolve().parent


def main():
 out=P/'fast_shadow_validation_v1';out.mkdir(exist_ok=False);begin=time.monotonic();signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('180s fast guard shadow validation')));signal.alarm(180)
 data=torch.load(ROOT/'experiments/paper_delivery_20261104/development_n50_seed614729.pt',weights_only=False)['data'];Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()));fast.install();fast.AUDIT_MASKS=True
 reference=P/'physical_native_dev4_v1';assert json.loads((reference/'report.json').read_text())['status']=='completed'
 rows=[];result=dict(status='running',scope='all24 prior v4 trajectories, full mask equality and independent real-update equality on legal physical candidates; tested CPU float32 scope, not arbitrary-backend proof',rows=rows)
 def save():result['seconds']=time.monotonic()-begin;(out/'report.json').write_text(json.dumps(result,indent=2))
 save()
 try:
  for f in sorted(reference.glob('*_*.json')):
   stored=json.loads(f.read_text())['rows']
   for record in stored:
    idx=record['instance'];fast.clear();state=State.initialize(sample_to_batch(data[idx]),**KW);checks=0;mask_checks=0;blank=torch.zeros((1,1,102),dtype=torch.bool)
    for choice in record['actions']:
     if bool(state.all_finished()):assert choice==0;continue
     mask=state.get_mask();mask_checks+=1;assert not bool(mask[0,0,choice])
     prob=fast.problem(state,0);snap=prob.capture(state,0)
     for node in range(1,101):
      if prob.step(snap,node) is None:continue
      predicted=prob.actual_step(snap,node);actual=State._before_physical_certificate_update(state,torch.tensor([node]),current_mask=blank);observed=prob.capture(actual,0)
      assert predicted==observed,(f.stem,idx,node,predicted,observed)
      checks+=1
     state=state.update(torch.tensor([choice]),current_mask=mask)
    assert bool(state.all_finished());rows.append(dict(model=f.stem,instance=idx,mask_checks=mask_checks,bit_exact_candidate_transitions=checks,stats=dict(fast.STATS)));save();print('SHADOW',len(rows),'/24',f.stem,idx,'masks',mask_checks,'transitions',checks,flush=True)
  result.update(status='passed',total_mask_checks=sum(r['mask_checks'] for r in rows),total_candidate_transition_checks=sum(r['bit_exact_candidate_transitions'] for r in rows))
 except BaseException as exc:result.update(status='failed',error=repr(exc));raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
