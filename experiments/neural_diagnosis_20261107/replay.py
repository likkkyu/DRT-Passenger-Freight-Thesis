"""Read-only development diagnosis of final hard4 rejection decisions.

Replays fixed existing actions without network training or test-set tuning.
Classifies voluntarily selected rejection, raw-mask exclusions, certificate
exclusions and <4 leftovers. A constrained prefix is not global infeasibility.
"""
import sys,json,time,hashlib,signal,cProfile,pstats
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
sys.path.insert(0,str(ROOT/'experiments/dispatch_clock_fix_20261106'))
from bootstrap import *
P=Path(__file__).resolve().parent
from clock_patch import install as clock
from timing_candidate import install as timing
from completion_guard import install as guard
clock();timing();guard()
sys.path.insert(0,str(ROOT/'experiments/hard4_speed_20261106'))
import admission_targeted as admission
admission.install()


def main():
 out=P/'development_replay_v1';out.mkdir(exist_ok=False);started=time.monotonic()
 signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('180s fixed development diagnosis cap')));signal.alarm(180)
 scenario=ROOT/'experiments/paper_delivery_20261104/development_n50_seed614729.pt';data=torch.load(scenario,map_location='cpu',weights_only=False)['data'];profile=json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text());Config.set_normalization_profile(50,profile)
 references=ROOT/'experiments/hard4_admission_20261106/dev4_v1'
 plan=dict(scope='first two fixed development instances, all six existing action traces; diagnostic not efficacy benchmark; no new optimization on 32-instance confirmation data',instances=[0,1],policies=['learned','service_first'],seeds=[1234,4321,8765],timeout_seconds=180,profiled_trace='learned1234 instance0 only; profiler overhead not ordinary runtime',scenario_sha256=hashlib.sha256(scenario.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
 (out/'plan.json').write_text(json.dumps(plan,indent=2));rows=[];report=dict(status='running',scope=plan['scope'],rows=rows)
 def save():report['seconds']=time.monotonic()-started;(out/'report.json').write_text(json.dumps(report,indent=2))
 save()
 try:
  for seed in plan['seeds']:
   for policy in plan['policies']:
    label=f'{policy}_{seed}';stored=json.loads((references/f'{label}.json').read_text())['rows']
    for i in plan['instances']:
     admission.clear();state=State.initialize(sample_to_batch(data[i]),**KW);events=[];mask_seconds=0.;begin=time.monotonic()
     profiler=cProfile.Profile() if seed==1234 and policy=='learned' and i==0 else None
     if profiler:profiler.enable()
     for step,node in enumerate(stored[i]['actions']):
      if bool(state.all_finished()):assert node==0;continue
      tick=time.monotonic();mask=state.get_mask();mask_seconds+=time.monotonic()-tick
      assert not bool(mask[0,0,node]),(label,i,step,node)
      if node==101:
       prob=admission.Problem(state,0);snap=prob.capture(state,0);remaining=snap.status.count(0);real=(~mask[0,0,1:101]).nonzero().flatten().tolist()
       raw=State._before_hard4_admission(state);base_real=(~raw[0,0,1:101]).nonzero().flatten().tolist()
       assert snap.node==0 and 1 not in snap.status
       if real:reason='voluntary_with_certified_service'
       elif remaining<4:reason='fewer_than_four_unstarted_at_depot'
       elif base_real:reason='no_certified_service_but_raw_mask_has_candidates'
       else:reason='raw_common_mask_has_no_service'
       if policy=='service_first':assert not real,('Rule policy mismatch',label,i,step)
       events.append(dict(step=step,remaining_unstarted=remaining,completed_total=snap.status.count(2),reason=reason,certified_real_nodes=[x+1 for x in real],raw_real_nodes=[x+1 for x in base_real],already_rejected=snap.status.count(3)))
      state=state.update(torch.tensor([node]),current_mask=mask)
     assert bool(state.all_finished())
     if profiler:
      profiler.disable();profiler.dump_stats(str(out/'learned1234_instance0.prof'))
      with (out/'profile_top.txt').open('w') as stream:pstats.Stats(profiler,stream=stream).strip_dirs().sort_stats('cumtime').print_stats(40)
     row=dict(model=label,policy=policy,seed=seed,instance=i,completed=stored[i]['audit']['completed'],rejected=len(events),rejection_events=events,mask_seconds=mask_seconds,elapsed_seconds=time.monotonic()-begin,profiled=profiler is not None,admission_stats=dict(admission.STATS));rows.append(row);save();print('DIAG',len(rows),'/12',label,i,'served',row['completed'],'reject_reasons',{r:sum(e['reason']==r for e in events) for r in sorted({e['reason'] for e in events})},flush=True)
  report['status']='passed';report['rejection_reason_counts']={reason:sum(e['reason']==reason for row in rows for e in row['rejection_events']) for reason in sorted({e['reason'] for row in rows for e in row['rejection_events']})}
 except BaseException as exc:report.update(status='failed',error=repr(exc));raise
 finally:save();signal.alarm(0)
if __name__=='__main__':main()
