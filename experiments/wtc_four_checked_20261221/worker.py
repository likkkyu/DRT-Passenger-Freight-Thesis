"""One single-threaded CPU worker. This file is called by run.py."""
from protocol import *
import copy
import ctypes as ct
import datetime
import gc
import random
import time
import traceback

def tensors(s):
    import torch
    formats={'pd_pair_mask':torch.bool,'pickup_delivery_pairs':torch.int64}
    return {k:torch.tensor(v,dtype=formats.get(k,torch.float32)) if isinstance(v,list) else v for k,v in s.items()}

def first_solution(sample,c,p,n):
    """Same deterministic earliest-deadline permutation and insertion as GA and SA."""
    import compare
    for k,v in compare.expected.items():
        assert c[k]==v
    xy=sample['depot']+[0.]*5
    for j in range(2*n):
        xy+=sample['loc'][j]+sample['time_windows'][j]+[sample[k][j] for k in ('demand_passenger','demand_cargo','node_type')]
    coeff=[1/p['energy_cost_raw'],1.5/p['passenger_delivery_delay_cost_raw'],
           2.5/p['cargo_delay_cost_raw'],60/p['vehicle_cost_norm']]
    order=sorted(range(1,n+1),key=lambda j:sample['time_windows'][j-1][1])
    handle=compare.lib.make_engine(n,(ct.c_double*len(xy))(*xy),(ct.c_double*4)(*coeff))
    try:
        out=(ct.c_int*(3*n+2))()
        score=compare.lib.solve(handle,(ct.c_int*n)(*order),out)
        return list(out[1:1+out[0]]),score
    finally:
        compare.lib.release_engine(handle)

def solve(row,m,r,context,smoke):
    n,i,s=row['n'],row['i'],row['sample']
    c,p,model,kw,inp=context
    seed=seed_for(n,i,m,r)
    extra={}
    wall=time.perf_counter()
    cpu=time.process_time()
    if m=='DRL':
        import decoder as drl
        drl.lazy.clear()
        for k in drl.STATS:
            drl.STATS[k]=0
        with drl.torch.no_grad():
            tensor_j,_,pi=model(drl.default_collate([inp]),return_pi=True,state_kwargs=kw)
            act=pi[0].tolist()
        stats=dict(tensor_objective=float(tensor_j.item()),decode='greedy_full',search_cap=drl.lazy.reference.MAX_SEARCH_NODES,
                   calls=int(drl.lazy.STATS['search_nodes']))
    elif m in ('GA','SA'):
        import compare
        budget=.45 if smoke else BUDGET[n]
        outcome=compare.run(inp,c,p,n,m,seed,budget)
        if not outcome['entries']:
            raise RuntimeError('No feasible submission in time. Keep the failure for review.')
        stamp,act=outcome['entries'][-1]
        stats=dict(outcome['stats'],budget_s=budget,submitted_ns=stamp)
        extra['initial_actions']=outcome['entries'][0][1]
    else:
        from scip_selective import SelectiveSCIP
        initial,score=first_solution(s,c,p,n)
        init_time=time.perf_counter()-wall
        # Machine float32 normalized demands represent integer passengers and cargo.
        exact=copy.copy(s)
        for k,cap in [('demand_passenger',15),('demand_cargo',20)]:
            exact[k]=[round(x*cap)/cap for x in s[k]]
            assert max(abs(x-y) for x,y in zip(exact[k],s[k]))<1e-7
        solver=SelectiveSCIP(c,p,vehicles=(n+5)//6,time_limit=1 if smoke else SCIP_SECONDS,
            threads=1,seed=seed,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=SCIP_TOL)
        try:
            stats=solver.solve(exact,warm_actions=initial)
            stats['insertion_s']=init_time
            act=stats.pop('actions')
            stats.pop('routes',None)
            if not act:
                raise RuntimeError('SCIP did not return a plan: '+str(stats))
        finally:
            if getattr(solver,'model',None) is not None:
                solver.model.freeProb()
    elapsed=time.perf_counter()-wall
    used=time.process_time()-cpu
    audit=replay(s,act,n,p)
    if m=='SCIP':
        warm=replay(s,initial,n,p)
        assert abs(warm['objective']-score)<1e-5
        extra.update(warm_audit=warm,warm_actions=initial)
    elif m=='DRL' and 'reference' in row:
        ref=row['reference']
        stats.update(reference_match=ref['plan_sha']==audit['plan_sha'] and ref['calls']==stats['calls'],
                     served_delta=audit['total']-ref['total'])
    elif m in ('GA','SA'):
        original,initial_score=first_solution(s,c,p,n)
        assert extra['initial_actions']==original and abs(initial_score-stats['objective'][0])<1e-6
    return dict(n=n,i=i,method=m,repeat=r,seed=seed,scenario=row['scenario'],smoke=smoke,
                elapsed_s=elapsed,cpu_s=used,stats=stats,audit=audit,actions=act,**extra)

def main():
    dest=Path(sys.argv[1])
    n,start,stride=map(int,sys.argv[2:5])
    phase=sys.argv[5]
    smoke=sys.argv[6]=='check'
    run_id=sha(dest/'manifest.json')
    os.environ['WTC_INSERT_LIB']=str(dest/'insert.so')
    import compare
    cfg=config(n)
    c,p=cfg['config'],cfg['profile']
    assert (n+5)//6==p['num_vehicles']
    if phase=='fast':
        import decoder as drl
        model,cc,pp,kw=drl.setup(n)
        assert c==cc and p==pp
        from state_mcvrptw_v2 import StateMCVRPPDTW as State
        assert not model.training and model.decode_type=='greedy'
        assert (model.embedding_dim,model.n_encode_layers,model.n_heads)==(256,6,8)
        assert model.project_step_context.in_features==model.reject_proj.in_features==260
        assert sum(k.endswith('.pd_bias') for k,_ in model.named_parameters())==6
        assert model._lazy_certificate_decoder_version==State._hard4_admission_version==4
        assert State._candidate_dispatch_clock_version==1 and drl.lazy.reference.MAX_SEARCH_NODES==2000
        assert kw==dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,
                        enable_viability_fallback=False,relax_pickup_commitment_trip_time=False)
        assert cfg['model']['epoch']=={25:8,50:5,100:10,200:6}[n]
        methods=['DRL','GA','SA']
    else:
        import scip_selective
        methods=['SCIP']
        model=kw=None
    rows=dataset(n)
    size=read(dest/'manifest.json')['scip_cases'] if phase=='scip' else CASES
    indices=list(range(size))
    random.Random(20270320+n).shuffle(indices)
    indices=indices[start::stride]
    if smoke:
        indices=[0]
    if phase=='fast':
        warm=rows[-1]
        sample=tensors(warm['sample'])
        for m in methods:
            solve(warm,m,0,(c,p,model,kw,sample),True)
    for i in indices:
        row=rows[i]
        inputs=tensors(row['sample']) if phase=='fast' else None
        jobs=[(m,r) for m in methods for r in range(1 if smoke else REPEATS[m])]
        random.Random(2027032000+1000*n+i).shuffle(jobs)
        for m,r in jobs:
            path=record_path(dest,n,i,m,r)
            if path.exists():
                validate(read(path),row,m,r,p,run_id,smoke)
                continue
            try:
                started=datetime.datetime.now().astimezone().isoformat()
                rec=solve(row,m,r,(c,p,model,kw,inputs),smoke)
                rec.update(run_id=run_id,started=started,pid=os.getpid(),parallel_workers=stride)
                if m=='DRL' and rec['stats'].get('reference_match') is False:
                    write(dest/'differences'/f'{n}_{i}.json',dict(expected=row['reference'],actual=rec))
                validate(rec,row,m,r,p,run_id,smoke)
                if inputs is not None:
                    assert drl.fingerprint(inputs)==row['scenario']
                else:
                    assert digest(row['sample'])==row['scenario']
                write(path,rec)
                print(n,i,m,r,rec['audit']['total'],round(rec['elapsed_s'],3),rec['stats'].get('status','ok'),
                      rec['stats'].get('reference_match',''),flush=True)
                if m=='SCIP':
                    gc.collect()
            except BaseException:
                write(dest/'errors'/f'{n}_{i}_{m}_{r}_{time.time_ns()}.json',
                      dict(scenario=row['scenario'],started=started,traceback=traceback.format_exc()))
                raise

if __name__=='__main__':
    main()
