"""Trace actual greedy actions. Change only depot self-loop handling in a second isolated call."""
from assess import *
from nets.attention_model import AttentionModel
sys.path.insert(0,str(D.parent/'reject_ablation_20261029'))
from depot_noop import suppress_depot_noop
import state_mcvrptw_v2 as statecode
def trace(model,data,ids,kwargs,guard):
    original=AttentionModel._get_log_p
    events=[[] for _ in ids];step=0
    def observe(self,fixed,state,*args,**kw):
        nonlocal step
        log_p,mask,debug=original(self,fixed,state,*args,**kw)
        at=state.prev_a.squeeze(-1)==0
        if guard:log_p=suppress_depot_noop(log_p,at)
        for j in range(len(ids)):
            if not at[j] or state.terminal_[j,0]:continue
            p=log_p[j,0,:]
            if int(p.argmax())!=0:continue
            pending=int((state.visited_[j,0,1:101]==0).sum())//2
            if not pending:continue
            events[j].append(dict(t=step,pending=pending,finite=int(torch.isfinite(p[1:]).sum()),
                pickups=int(torch.isfinite(p[1:51]).sum()),decline=int(torch.isfinite(p[101])),
                next_action=int(p[1:].argmax())+1 if torch.isfinite(p[1:]).any() else -1,
                streak=int(kw['consecutive_depot'][j]),dead=int(state.deadlock_count[j,0]),
                used=int(state.used_vehicles[j,0])))
        step+=1
        return log_p,mask,debug
    AttentionModel._get_log_p=observe
    try:zz=decode(model,data,ids,kwargs)
    finally:AttentionModel._get_log_p=original
    for a,e in zip(zz,events):
        check(all(a['act'][q['t']]==0 for q in e),'selection')
        a['events']=e
        a['audit']=audit_routes(data[a['i']],a['paths'],physical)
    return zz
def run(out,source,seeds):
    verify_files()
    data,h=opening(source)
    results=[]
    for seed in seeds:
        run=f'road_native_formal_n512_seed{seed}_v1'
        p=read(R/run/'protocol.json')
        ids=p['validation_indices'] if source=='native512' else list(range(128))
        model,epoch,ch=load_model(run,'best')
        check(model.max_consecutive_depot==8,'decoder')
        ref=read(R/f'road_native_formal_test_v1_neural_seed{seed}_decoder_v2_cost_v2.json')
        check(ch==ref['checkpoint_sha256'] and epoch==ref['checkpoint_epoch'] and
              sha(ROOT/'state_mcvrptw_v2.py')==ref['state_code_sha256'] and
              sha(ROOT/'nets/attention_model.py')==ref['attention_model_code_sha256'],'model')
        if source=='native128':check(h==ref['test_pool_sha256'],'test')
        else:check(h==p['pool_sha256'],'valid')
        base=R/f'road_native_formal_test_v1_neural_lns3s_model{seed}_search1234'
        valid={z['i']:z for z in map(json.loads,(D/'validation_a'/(run+'_best.jsonl')).read_text().splitlines())}
        t=time.monotonic()
        with (out/f'seed{seed}.jsonl').open('x') as f:
            for start in range(0,len(ids),8):
                group=ids[start:start+8]
                old=trace(model,data,group,p['state_kwargs'],False)
                replay=start==0 or any(a['events'] for a in old)
                new=trace(model,data,group,p['state_kwargs'],True) if replay else old
                for a,b in zip(old,new):
                    i=a['i']
                    if source=='native128':
                        target=read(base/f'instance_{i:03d}.json')['neural']
                        route_same=a['paths']==target['routes']
                        expected=ref['rows'][i]['decoder_candidate_objective_cost']
                    else:
                        route_same=a['paths']==valid[i]['paths']
                        expected=valid[i]['J']
                    print(json.dumps(dict(i=i,seed=seed,rerun=replay,reference=expected,
                        same=route_same,before=a,after=b),separators=(',',':')),file=f)
                f.flush()
                print(source,seed,start,len([a for a in old if a['events']]),round(time.monotonic()-t,2),flush=True)
        results.append(dict(seed=seed,epoch=epoch,checkpoint=ch,source=source,sha=h,seconds=time.monotonic()-t,guard=sha(D.parent/'reject_ablation_20261029/depot_noop.py')))
    table(out/'meta.csv',results)
if __name__=='__main__':run(fresh(sys.argv[1]),sys.argv[2],list(map(int,sys.argv[3:])))
