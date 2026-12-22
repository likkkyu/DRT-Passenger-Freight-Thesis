"""Small CPU calibration on the four non-test rows only. No batch launcher."""
import argparse
import datetime
import math
import os
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
CHECKED=HERE.parent/'wtc_four_checked_20261221'
sys.path.insert(0,str(CHECKED))
from protocol import ROOT, TIMING, SIZES, config, dataset, read, write, sha, replay, verify_inputs
from worker import tensors

OUTPUT=ROOT/'outputs/wtc_shared_decoder_20261221'
CAP={25:6,50:12,100:28,200:65}
METHODS=('DRL','GA','SA')
POP=4
MUTATION=.2
T0=50.
COOLING=.995
SEED=202612210


def token_ids(n):
    # Each service node has one rank. Each successive return/rejection has its
    # own rank, so a single high-ranked reject cannot repeat indefinitely.
    k=(n+5)//6
    return [0]+list(range(3*n+1,3*n+k)), list(range(2*n+1,3*n+1))


def initial(n,seed):
    order=list(range(3*n+(n+5)//6))
    random.Random(seed).shuffle(order)
    return order


def swap(order,rng):
    a,b=rng.sample(range(len(order)),2)
    child=order.copy()
    child[a],child[b]=child[b],child[a]
    return child


def child_of(a,b,rng):
    # As in ga_mcvrppdtw.py, inherit a segment and fill unused genes in B order.
    left,right=sorted(rng.sample(range(len(a)),2))
    block=a[left:right+1]
    used=set(block)
    rest=[k for k in b if k not in used]
    child=rest[:left]+block+rest[left:]
    return swap(child,rng) if rng.random()<MUTATION else child


def reset(drl):
    drl.lazy.clear()
    for key in drl.STATS:
        drl.STATS[key]=0


def decode(drl,inp,kw,n,order=None,trace=None):
    """The only policy input to a non-neural candidate is a rank permutation."""
    from nets.attention_model import AttentionModel
    torch=drl.torch
    state=drl.MCVRPPDTW.make_state(inp,**kw)
    adapter=SimpleNamespace(decode_type='greedy')
    dep,rej=token_ids(n)
    if trace is None:
        assert sorted(order)==list(range(3*n+len(dep)))
        rank=[0]*len(order)
        for pos,token in enumerate(order):
            rank[token]=-pos
        logits=torch.tensor([rank[:2*n+2]],dtype=torch.float32)
    u=v=0
    actions=[]
    while not state.all_finished():
        assert len(actions)<2*n+len(dep)
        mask=state.get_mask()[:,0,:].bool()
        if trace is None:
            if u<len(dep):
                logits[0,0]=rank[dep[u]]
            else:
                assert mask[0,0]
            if v<len(rej):
                logits[0,2*n+1]=rank[rej[v]]
            else:
                assert mask[0,2*n+1]
            log_p=torch.log_softmax(logits.masked_fill(mask,-math.inf),dim=-1)
        else:
            log_p,expected=trace[len(actions)]
            assert torch.equal(expected.bool(),mask)
        adapter._lazy_certificate_state=state
        selected=AttentionModel._select_node(adapter,log_p,mask)
        final=adapter._lazy_certificate_final_mask[:,None,:]
        node=int(selected.item())
        assert not final[0,0,node]
        actions.append(node)
        u+=int(node==0)
        v+=int(node==2*n+1)
        state=state.update(selected,current_mask=final)
    assert trace is None or len(actions)==len(trace)
    pi=torch.tensor([actions],dtype=torch.long)
    cost,_=drl.MCVRPPDTW.get_costs(inp,pi)
    return cost.item(),actions


def network(model,inp,kw):
    cost,_,pi=model(inp,return_pi=True,state_kwargs=kw)
    return cost.item(),pi[0].tolist()


def warm_check(drl,model,row,kw,p):
    # Capture DRL decisions for a parity assertion only. The trace is discarded
    # before timing. Neither baseline receives a route, network score or logit.
    n=row['n']
    inp=drl.default_collate([tensors(row['sample'])])
    trace=[]
    original=model._select_node
    def logged(logits,mask):
        trace.append((logits.clone(),mask.clone()))
        return original(logits,mask)
    reset(drl)
    model._select_node=logged
    try:
        score,seq=network(model,inp,kw)
    finally:
        del model._select_node
    calls=drl.lazy.STATS['search_nodes']
    reset(drl)
    again,path=decode(drl,inp,kw,n,trace=trace)
    assert path==seq and score==again and calls==drl.lazy.STATS['search_nodes']
    audit=replay(row['sample'],seq,n,p)
    assert abs(audit['objective']-score)<.02
    return dict(actions=len(seq),plan_sha=audit['plan_sha'],calls=calls,score=score,
                identical_masks=True,identical_actions=True)


def search(method,n,rng,seed,evaluate):
    stats=dict(generations=0,offspring=0,proposals=0,accepted=0,changed=0)
    first=initial(n,seed)
    score=evaluate(first)
    if score is None:
        return stats
    if method=='SA':
        temperature=T0
        current=first
        while True:
            proposal=swap(current,rng)
            value=evaluate(proposal)
            if value is None:
                break
            stats['proposals']+=1
            delta=value-score
            if delta<0 or rng.random()<math.exp(-delta/max(temperature,1e-6)):
                stats['accepted']+=1
                stats['changed']+=int(value!=score)
                current,score=proposal,value
            temperature*=COOLING
    elif method=='GA':
        population=[(score,first)]
        for _ in range(POP-1):
            candidate=first.copy()
            rng.shuffle(candidate)
            cost=evaluate(candidate)
            if cost is None:
                return stats
            population.append((cost,candidate))
        while True:
            population.sort(key=lambda x:x[0])
            generation=population[:1]
            for _ in range(POP-1):
                a,b=rng.sample(population[:POP//2],2)
                child=child_of(a[1],b[1],rng)
                cost=evaluate(child)
                if cost is None:
                    return stats
                stats['offspring']+=1
                generation.append((cost,child))
            stats['generations']+=1
            population=generation
    else:
        raise ValueError(method)
    return stats


def timed(drl,model,row,method,kw,p,limit):
    n=row['n']
    seed=SEED+n*100
    search_seed=seed+METHODS.index(method)
    assert (method=='DRL')==(model is not None)
    history=[]
    begin=time.perf_counter_ns()
    deadline=begin+int(limit*1e9)
    inp=drl.default_collate([tensors(row['sample'])])
    rng=random.Random(search_seed)
    def evaluate(order):
        if time.perf_counter_ns()>=deadline:
            return None
        reset(drl)
        score,seq=(network(model,inp,kw) if method=='DRL' else decode(drl,inp,kw,n,order))
        now=time.perf_counter_ns()
        history.append(dict(score=score,actions=seq,priority=order,submit_ns=now-begin,
                            on_time=now<=deadline,search_nodes=drl.lazy.STATS['search_nodes']))
        return score if now<=deadline else None
    if method=='DRL':
        evaluate(None)
        stats={}
    else:
        stats=search(method,n,rng,seed,evaluate)
    elapsed=(time.perf_counter_ns()-begin)/1e9
    # Identical checks outside the timed section, including any late evaluation.
    assert history
    for item in history:
        a=replay(row['sample'],item['actions'],n,p)
        assert abs(a['objective']-item['score'])<.02 and math.isfinite(item['score'])
        item['audit']=a
    eligible=[j for j,x in enumerate(history) if x['on_time']]
    best=min(eligible,key=lambda j:history[j]['score'],default=None)
    return dict(n=n,method=method,scenario=row['scenario'],pilot_only=True,
                seed=search_seed if method!='DRL' else None,init_seed=seed if method!='DRL' else None,
                cap_s=limit,elapsed_s=elapsed,first_s=history[0]['submit_ns']/1e9,
                completed=len(eligible),late=len(history)-len(eligible),best=best,stats=stats,history=history)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('n',type=int,choices=SIZES)
    args=parser.parse_args()
    n=args.n
    ix=verify_inputs()
    import decoder as drl
    assert Path(drl.__file__).resolve()==TIMING/'decoder.py'
    assert drl.torch.get_num_threads()==drl.torch.get_num_interop_threads()==1
    assert 'compare' not in sys.modules and 'scip_selective' not in sys.modules
    rows=dataset(n)
    row=rows[-1]
    assert row['i']==-1 and row['scenario'] not in {r['scenario'] for r in rows[:-1]}
    model,c,p,kw=drl.setup(n)
    cfg=config(n)
    assert c==cfg['config'] and p==cfg['profile'] and kw==cfg['kwargs']
    assert model.decode_type=='greedy' and not model.training and model._lazy_certificate_decoder_version==4
    assert drl.lazy.reference.MAX_SEARCH_NODES==2000
    assert kw==dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,
                    enable_viability_fallback=False,relax_pickup_commitment_trip_time=False)
    order=list(METHODS)
    random.Random(SEED+n).shuffle(order)
    folder=OUTPUT/f'n{n}'
    folder.mkdir(exist_ok=False,parents=True)
    metadata=dict(inputs=ix,code=sha(HERE/'pilot.py'),model=cfg['model']['sha256'],n=n,scenario=row['scenario'],
                  sample_i=row['i'],sample_seed=row['data_seed'],cap=CAP[n],order=order,
                  python=sys.version,torch=drl.torch.__version__,threads=1,history='pilot_only',
                  started=datetime.datetime.now().astimezone().isoformat())
    write(folder/'manifest.json',metadata)
    with drl.torch.no_grad():
        parity=warm_check(drl,model,row,kw,p)
        write(folder/'parity.json',parity)
        print(n,'mask/action/score parity OK',parity['actions'],flush=True)
        results={}
        for method in order:
            rec=timed(drl,model if method=='DRL' else None,row,method,kw,p,CAP[n])
            write(folder/(method+'.json'),rec)
            print(n,method,'first',round(rec['first_s'],3),'in budget',rec['completed'],
                  'late',rec['late'],rec['stats'],flush=True)
            results[method]=rec
    a,b=[results[k]['history'][0] for k in ('GA','SA')]
    assert a['priority']==b['priority'] and a['actions']==b['actions'] and a['score']==b['score']
    assert results['DRL']['history'][0]['audit']['plan_sha']==parity['plan_sha']
    assert 'compare' not in sys.modules and 'scip_selective' not in sys.modules
    write(folder/'done.json',dict(parity=True,shared_start=True,no_insertion=True,
            adequate_functional_test=bool(results['GA']['stats']['generations'] and
                    results['SA']['stats']['proposals'] and results['DRL']['completed'])))


if __name__=='__main__':
    main()
