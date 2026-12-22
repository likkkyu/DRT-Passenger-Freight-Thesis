"""Local score-function Jacobians. Never construct an optimizer or write a checkpoint."""
from lineage import *
import math,resource,gc
def roll(m,params,data,kw,seed,lossfn,original):
    m.load_state_dict(original,strict=True)
    m.train();m.set_decode_type('sampling')
    batch=batch_of(data);torch.manual_seed(seed)
    c,l,pi=m(batch,return_pi=True,state_kwargs=kw)
    check(l.requires_grad and not c.requires_grad and l.shape==c.shape==(len(data),))
    cost,dt=legacy.Problem.get_costs(batch,pi,return_details=True)
    check(torch.equal(cost,c) and torch.isfinite(l).all().item())
    loss,logged=lossfn(c[:,None],l[:,None],baseline_mode='auto')
    check(logged==c.mean())
    def flat(target,keep):
        gs=torch.autograd.grad(target,params,retain_graph=keep,allow_unused=True)
        return torch.cat([(v.detach() if v is not None else torch.zeros_like(p)).reshape(-1) for v,p in zip(gs,params)])
    direct=flat(loss,True)
    jets=torch.stack([flat(q,i+1<len(data))for i,q in enumerate(l)])
    check(torch.isfinite(direct).all() and torch.isfinite(jets).all(),'non-finite gradients')
    norm=float(direct.norm())
    relative=float((jets.T@((c-c.mean())/len(c))-direct).norm())/max(norm,1.e-12)
    check(relative<1.e-4,'gradient mismatch',relative)
    # Preserve one tensor per trained parameter, as the archived optimizer would see it.
    dummy=[q.detach()for q in params]
    for p,x in zip(dummy,direct.split([q.numel()for q in params])):p.grad=x.reshape_as(p).clone()
    upper=float(torch.nn.utils.clip_grad_norm_(dummy,1.))
    clipped=float(torch.cat([p.grad.flatten()for p in dummy]).double().norm())
    exact=float(direct.double().norm())
    clipping_error=abs(clipped-min(1.,exact))
    check(math.isfinite(clipped) and math.isfinite(upper),'invalid norm')
    fields='completed_orders rejected_orders unfulfilled_orders active_rejected_orders weighted_energy_cost weighted_delay_cost weighted_vehicle_cost normalized_cargo_delay_cost normalized_passenger_penalty cargo_delay_cost_raw reject_penalty unfulfilled_penalty trip_overtime_penalty used_vehicles'.split()
    logs=[]
    for i,s in enumerate(data):
        z={k:float(dt[k][i])for k in fields}
        check(z['completed_orders']+z['rejected_orders']+z['unfulfilled_orders']==batch['n_orders'],'conservation')
        check(z['rejected_orders']*575==z['reject_penalty'] and z['unfulfilled_orders']*750==z['unfulfilled_penalty'])
        logs.append(dict(id=fingerprint(s),J=float(c[i]),ll=float(l[i].detach()),actions=pi[i].tolist(),**z))
    return jets,dict(seed=seed,loss=float(loss.detach()),norm=exact,fp32_flat=norm,torch_norm=upper,clipping_error=clipping_error,clipped=clipped,relative=relative,records=logs)
def run(out,n,lo,hi):
    hold,_=legacy.init(VERSION,out)
    loss=training_func('_pomo_loss')
    state=training_func('_build_state_kwargs')
    dataset=legacy.ds(num_samples=19,graph_size=n,seed=SEED)
    t=time.monotonic()
    for e in ([10,9] if n==100 else [6,7]):
        a,h=checkpoint(n,e)
        args=a['args']
        check(not a['distributed_training'] and args['pomo_size']==args['grad_accum_steps']==1 and args['max_grad_norm']==1. and args['baseline_mode']=='auto')
        m,kw,digest=legacy.model(n,e)
        check(h==digest and kw==state(types.SimpleNamespace(args=types.SimpleNamespace(**args)),True))
        for x in ['energy','delay','vehicle','reject','unfulfilled','trip_overtime']:
            check(getattr(legacy.config,'ALPHA_'+x.upper())==args['alpha_'+x])
        opt=a['optimizer_state_dict']
        steps=sorted(set(int(v['step']) for v in opt['state'].values()))
        check(steps==[e*342],steps)
        params=[p for p in m.parameters()if p.requires_grad]
        names=[key for key,p in m.named_parameters() if p.requires_grad]
        info=dict(n=n,e=e,h=h,steps=steps,checkpoint_AMP=a['amp_dtype'],kwargs=kw,seed=SEED,profile=a['normalization_profile'],
             lr=opt['param_groups'][0]['lr'],weight_decay=opt['param_groups'][0]['weight_decay'],
             shapes={key:list(p.shape)for key,p in zip(names,params)},parameters=sum(p.numel()for p in params))
        save(out/f'info{e}.json',info)
        weights=a['model_state_dict'];del opt,a
        for b in range(lo,hi):
            start=time.monotonic()
            data=[dataset[j]for j in range(b*3,min(b*3+3,len(dataset)))]
            vectors=[];results=[]
            for s in range(1 if len(data)==1 else 2):
                v,r=roll(m,params,data,kw,261222600+10*b+s,loss,weights)
                vectors.append(v);results.append(r)
                if len(data)==1:check(r['loss']==0==r['norm'])
            J=torch.cat(vectors)
            # Dot products in double precision in chunks.
            gram=torch.zeros((len(J),len(J)),dtype=torch.float64)
            for block in J.split(32768,dim=1):
                q=block.double();gram+=q@q.T
            z=dict(n=n,e=e,b=b,rolls=results,gram=gram.tolist(),seconds=time.monotonic()-start,maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            save(out/f'e{e}_{b}.json',z)
            print(n,e,b,round(z['seconds'],2),round(z['maxrss']/2**20),[round(r['norm'],2)for r in results],flush=True)
            del v,vectors,J
            gc.collect()
        check(all(torch.equal(p.detach(),weights[key])for key,p in m.named_parameters()))
        del m,params,weights
    save(out/'done.json',dict(seconds=time.monotonic()-t))
if __name__=='__main__':run(new(),*map(int,sys.argv[2:]))
