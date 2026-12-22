"""Rebuild RNG and compare scalar physical replay with frozen tensor costs."""
from paths import *
from dev import L
from unittest.mock import patch
def trace(g,n,scores):
    rr=random.Random(g[0]['seed']);order=list(range(3*n+(n+5)//6))
    random.Random(g[0]['shared']).shuffle(order)
    assert digest(order)==g[0]['order_sha']
    current=0;T=g[0]['t0'];decisions=[];c=collections.Counter()
    for j,r in enumerate(g[1:],1):
        a,b=rr.sample(range(len(order)),2)
        child=order.copy();child[a],child[b]=child[b],child[a]
        if digest(child)!=r['order_sha']:return None
        d=scores[j]-scores[current]
        u=rr.random() if d>=0 else None
        choose=(u is None or u<math.exp(-d/T))
        excess=g[current]['audit']['total']-r['audit']['total']
        label='fewer' if excess>0 else 'up'if not excess and d>0 else 'other'
        c[label]+=1;c['accept_'+label]+=choose
        c['accepted']+=choose;c['changed']+=choose and d!=0
        if choose:order,current=child,j
        decisions.append((choose,u is None))
        T*=.995
    return c,current,decisions
def first(a,b):return next((j for j,(x,y)in enumerate(zip(a,b),1) if x!=y),0)
def check(out):
    drl,ix=ex.inputs()
    sys.path.insert(0,str(E/'thesis_stage1_20261221'))
    from model import Scenario,evaluate,legacy
    path=D/'dev_a'
    meta=read(path/'meta.json')
    assert ix==meta['ix'] and meta['sources']==ex.source_hashes() and meta['arms']==ARMS
    for p,h in meta['data'].items():assert sha(ROOT/p)==h
    old={(int(v['n']),int(v['i']),v['arm']):v for v in rows(path/'summary.csv')}
    allrows=[];cases=[]
    for n in (25,50):
        profile=ex.config(n)['profile']
        cfg=drl.ac.Config;assert cfg.ALPHA_REJECT==575
        cfg.set_normalization_profile(n,profile)
        for i,row in enumerate(read(ex.CAL/f'data_{n}.json')):
            data=list(map(json.loads,(path/f'case_{n}_{i}.jsonl').read_text().splitlines()))
            assert len(data)==3*L
            inp=drl.default_collate([ex.tensors(row['sample'])])
            ref=None;old_costs={}
            for name,t in ARMS.items():
                g=[z for z in data if z['arm']==name];assert len(g)==L
                v=old.pop((n,i,name));native=[]
                for j,z in enumerate(g):
                    assert (z['n'],z['i'],z['t0'],z['j'],z['scenario'])==(n,i,t,j,digest(row['sample']))
                    assert (z['shared'],z['seed'])==ex.seeds(n,i,0,'SA',True)
                    seq=z['sequence'];a=z['audit']
                    assert a==ex.replay(row['sample'],seq,n,profile)
                    b=evaluate(row['sample'],seq,Scenario(n,(n+5)//6))
                    for k,w in dict(passenger=b['pax'],cargo=b['cargo'],ontime_cargo=b['cargo_ontime'],ontime_pax=b['pax'],
                        trips=b['trips'],energy=b['energy_kwh'],km=b['km'],cargo_late_min=b['cargo_late_min'],unserved=b['rejected'],objective=legacy(b,profile)).items():
                        assert math.isclose(a[k],w,abs_tol=1e-7,rel_tol=1e-11)
                    if a['plan_sha']not in old_costs:
                        pi=drl.torch.tensor([seq],dtype=drl.torch.long)
                        cost,f=drl.MCVRPPDTW.get_costs(inp,pi,return_details=True)
                        assert f['unfulfilled_penalty'].item()==0 and f['active_rejected_orders'].item()==a['unserved']
                        with patch.object(cfg,'ALPHA_REJECT',500.):
                            low,_=drl.MCVRPPDTW.get_costs(inp,pi)
                        old_costs[a['plan_sha']]=cost.item(),low.item()
                    archived,low=old_costs[a['plan_sha']]
                    assert archived==z['score']
                    native.append(low)
                    allrows.append(dict(n=n,i=i,arm=name,j=j,score=archived,physical=a['objective'],native500=low,
                        error500=low-(archived-75*a['unserved']),error575=archived-a['objective']))
                result=trace(g,n,[z['score'] for z in g]);cnt,last,dd=result
                assert (cnt['accepted'],cnt['changed'])==(int(v['accepted']),int(v['changed']))
                best=min(range(L),key=lambda j:g[j]['score'])
                assert best==int(v['pos'])
                if name=='ref':ref=dd
                q=trace(g,n,native)
                aa=g[best]['audit']
                cases.append(dict(n=n,i=i,arm=name,first_diverge=first(ref,dd),order_diff500=(q is None),
                    decision_diff500=first(dd,q[2]) if q else '',winner_diff500=int(native.index(min(native))!=best),
                    end=g[last]['audit']['total'],best=aa['total'],pax=aa['passenger'],cargo=aa['cargo'],timely=aa['ontime_cargo'],
                    km=aa['km'],trips=aa['trips'],score=g[best]['score'],plan=aa['plan_sha'],
                    **{k:cnt[k] for k in ['up','accept_up','fewer','accept_fewer','accepted','changed']}))
    assert not old and len(cases)==24 and len(allrows)==600
    table(out/'verified.csv',cases);table(out/'costs.csv',allrows)
    print(len(allrows),len(cases),max(abs(z['error575'])for z in allrows))
if __name__=='__main__':check(fresh())
