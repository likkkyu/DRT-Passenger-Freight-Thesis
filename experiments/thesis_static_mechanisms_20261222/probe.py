"""Check the two n100 cases identified by returns.py using the exact frozen policy."""
import sys
import json
from dataio import Archive, D, output, rows, check, table, digest
from engine import frozen as d, torch, default_collate


def tensors(x):
    formats={'pd_pair_mask':torch.bool,'pickup_delivery_pairs':torch.int64}
    return {k:torch.tensor(v,dtype=formats.get(k,torch.float32)) if isinstance(v,list) else v for k,v in x.items()}


def main(tag):
    n=100
    arc=Archive()
    candidates={(int(r['i']),int(r['step'])):r for r in rows(D/'return_b/returns.csv') if int(r['n'])==n}
    cases={i for (i,s),r in candidates.items() if int(r['addable_cargo'])}
    check(cases=={130,171},cases)
    model,c,p,kw=d.setup(n)
    check(p==arc.config(n)['profile'] and model.decode_type=='greedy' and not model.training,'profile')
    events=[]
    checks=[]
    for i,x in arc.scenarios(n):
        if i not in cases:
            continue
        expected=arc.winner(n,i)
        inp=default_collate([tensors(x)])
        d.lazy.clear()
        for k in d.STATS:
            d.STATS[k]=0
        original=model._select_node
        actions=[]
        def logged(logp,mask):
            chosen=original(logp,mask)
            a=chosen.item()
            actions.append(a)
            if a==0:
                step=len(actions)
                r=candidates[i,step]
                final=model._lazy_certificate_final_mask
                physical=set(map(int,r['possible_ids'].split()))
                extra=set(map(int,r['addable_ids'].split()))
                allowed={k for k in range(1,n+1) if not final[0,k]}
                check(not final[0,0] and all(logp[0,k]<=logp[0,0] for k in allowed),'rank')
                events.append(dict(i=i,step=step,trip=int(r['trip']),direct=len(physical),
                    released=len(allowed),common=len(allowed&physical),addable=len(extra),
                    certified_extra=' '.join(map(str,sorted(allowed&extra))),
                    blocked_extra=' '.join(map(str,sorted(extra-allowed))),
                    initial_block=' '.join(str(k) for k in sorted(extra) if mask[0,k]),
                    return_logp=logp[0,0].item(),
                    return_margin=json.dumps({k:(logp[0,0]-logp[0,k]).item() for k in sorted(allowed&extra)})))
            return chosen
        model._select_node=logged
        try:
            with torch.no_grad():
                cost,_,pi=model(inp,return_pi=True,state_kwargs=kw)
        finally:
            del model._select_node
        calls=d.lazy.STATS['search_nodes']
        check(actions==pi[0].tolist()==expected['actions'] and calls==expected['calls']
              and abs(cost.item()-expected['score'])<.02,'not identical',i,cost.item(),calls,expected['calls'])
        checks.append(dict(i=i,calls=calls,score=cost.item(),plan_sha=digest(actions),torch=str(torch.__version__)))
        print(checks[-1],flush=True)
    check(len(checks)==len(cases),'coverage')
    for row in events:
        if row['addable']:
            print(row)
    out=output(tag)
    table(out/'checks.csv',checks)
    table(out/'events.csv',events)

if __name__=='__main__':
    main(sys.argv[1])
