"""Frozen weights. Keep exact action and state records, including at-depot selections prior to termination."""
from source import *
def init(tag,out):
    global ds,Problem,AM,State,config,rule
    archive=deploy(tag,out)
    from problem_mcvrptw_v2 import Config,MCVRPPDTW,MCVRPPDTWDataset
    from nets.attention_model import AttentionModel
    from state_mcvrptw_v2 import StateMCVRPPDTW
    ds,Problem,AM,State,config=MCVRPPDTWDataset,MCVRPPDTW,AttentionModel,StateMCVRPPDTW,Config
    f=D.parent/'reject_ablation_20261029/depot_noop.py'
    sys.path.insert(0,str(f.parent))
    from depot_noop import suppress_depot_noop
    rule=suppress_depot_noop
    return archive,sha(f.read_bytes())
def model(n,e):
    a,h=checkpoint(n,e)
    ar=a['args']
    config.set_normalization_profile(n,dict(a['normalization_profile']))
    opts={k:ar[k] for k in ('embedding_dim','hidden_dim','n_encode_layers','tanh_clipping','normalization','n_heads','checkpoint_encoder','shrink_size','max_decode_steps','max_consecutive_depot','reject_init_bias','decode_pickup_urgency_bias','decode_pickup_urgency_horizon_hours')}
    m=AM(problem=Problem,mask_inner=True,mask_logits=True,**opts)
    m.load_state_dict(a['model_state_dict'],strict=True);m.eval();m.set_decode_type('greedy')
    kw={k:ar[k] for k in ('deadlock_limit','max_concurrent_open_orders','min_orders_per_dispatch','enable_delivery_viability','enable_viability_fallback','relax_pickup_commitment_trip_time')}
    kw.update(allow_reject=True,benchmark_timing=False)
    return m,kw,h
def trace(m,kw,items,guard,verbose=False):
    batch=batch_of(items);b=len(items);n=batch['n_orders']
    get=AM._get_log_p;update=State.update
    t=time.monotonic();step=0
    hist=[[] for x in items];scores={};end=[None]*b
    def prob(self,fixed,state,*a,**k):
        p,mask,deb=get(self,fixed,state,*a,**k)
        if guard:p=rule(p,state.prev_a.squeeze(-1)==0)
        scores.update(p=p[:,0],streak=k['consecutive_depot'])
        return p,mask,deb
    def save_state(self,selected,current_mask=None):
        nonlocal step
        z=update(self,selected,current_mask=current_mask)
        if verbose and step%50==0:print('step',step,round(time.monotonic()-t,2),flush=True)
        finished=z.get_finished()
        for i in range(b):
            if end[i] is not None:continue
            p=scores['p'][i];pick=int(selected[i]);at=int(self.prev_a[i,0])
            rej=(z.rejected_[i].reshape(-1)>self.rejected_[i].reshape(-1)).nonzero().flatten().tolist()
            finite=torch.isfinite(p[1:])
            rec=dict(action=pick,prev=at,dead=int(z.deadlock_count[i,0]),rej=rej,
                pickups=int(finite[:n].sum()),drop=int(finite[n:2*n].sum()),reject=int(finite[-1]),
                streak=int(scores['streak'][i]),used=int(z.used_vehicles[i,0]))
            if not at and not pick:
                rec.update(next_action=int(p[1:].argmax())+1 if finite.any() else -1,
                    gap=float(p[0]-p[1:].max()) if finite.any() else None)
            hist[i].append(rec)
            if finished[i]:end[i]=step
        step+=1
        return z
    AM._get_log_p=prob;State.update=save_state
    try:
        with torch.no_grad():
            cost,lp,pi=m(batch,return_pi=True,state_kwargs=kw)
            _,details=Problem.get_costs(batch,pi,return_details=True)
    finally:AM._get_log_p=get;State.update=update
    rr=[]
    for i,h in enumerate(hist):
        seq=pi[i].tolist()
        check([r['action'] for r in h]==seq[:len(h)] and not any(seq[len(h):]),'actions')
        d={k:float(details[k][i].item()) for k in ('completed_orders','rejected_orders','unfulfilled_orders','untouched_unrejected_orders','pickup_only_orders','trip_overtime_penalty','passenger_excess_ride_time_violations')}
        check(d['completed_orders']+d['rejected_orders']+d['unfulfilled_orders']==n,'balance')
        events=[j for j,r in enumerate(h) if not r['prev'] and not r['action'] and r['next_action']!=-1]
        rr.append(dict(sha=identity(items[i]),steps=len(h),end=end[i],J=cost[i].item(),pi=seq,hist=h,events=events,**d))
    print('guard',guard,'seconds',round(time.monotonic()-t,3),[(q['steps'],q['completed_orders'],q['unfulfilled_orders'],len(q['events'])) for q in rr],flush=True)
    return rr
def run(folder,version,n,e,first,count,mode):
    out=fresh(folder);archive,rule_sha=init(version,out)
    st=time.monotonic()
    m,kw,h=model(n,e)
    check(first%3==0 and count%3==0 and 0<=first<first+count<=500)
    data=ds(num_samples=first+count,graph_size=n,seed=1234)
    save(out/'inputs.json',dict(tag=version,n=n,e=e,first=first,count=count,mode=mode,checkpoint=h,kw=kw,rule=rule_sha,seed=1234))
    for j in range(first,first+count,3):
        t=time.monotonic();items=[data[k] for k in range(j,j+3)]
        a=trace(m,kw,items,False,j==first);save(out/f'raw_{j}.json',a)
        if mode=='both' or (mode=='event' and (j==0 or any(x['events'] for x in a))):
            z=trace(m,kw,items,True);save(out/f'guard_{j}.json',z)
        print('batch',j,'seconds',round(time.monotonic()-t,3),flush=True)
    save(out/'done.json',dict(seconds=time.monotonic()-st))
if __name__=='__main__':run(sys.argv[1],sys.argv[2],*map(int,sys.argv[3:7]),sys.argv[7])
