from experiment import *
from engine import KW,MCVRPPDTW,default_collate,referee
from model import evaluate
import gzip
def advance(batch,seq,kw=KW):
    # No rejection target depends on the supplied mask. Deadlock streak can
    # only reach one on a non-consecutive depot visit. See state.update.
    state=MCVRPPDTW.make_state(batch,**kw)
    mask=torch.zeros_like(state.visited_,dtype=torch.bool)
    for node in seq:
        assert node or int(state.prev_a.item())>0
        state=state.update(torch.tensor([node]),current_mask=mask)
    assert not state.terminal_.any()
    return state
def ranks(model,batch,state,seq,choices,dtype,width):
    model.to(dtype=dtype)
    b={k:(t.to(dtype=dtype) if t.is_floating_point() else t) for k,t in batch.items()}
    b={k:t.expand(width,*t.shape[1:]).contiguous() for k,t in b.items()}
    emb=model.embedder(model._init_embed(b),pd_pair_mask=model._build_pd_pair_mask(b))[0]
    fixed=model._precompute(emb[:1])
    p,mask,_=model._get_log_p(fixed,state,consecutive_depot=torch.tensor([int(seq[-1]==0)]))
    a,c=choices
    top=torch.topk(p[0,0],k=5)
    assert all(not mask[0,0,j] for j in choices)
    y=p[0,0]
    return dict(width=width,dtype=str(dtype),top=top.indices.tolist(),scores=top.values.tolist(),
        first=float(y[a]),second=float(y[c]),diff=float(y[a]-y[c]),rank=[int((y>y[j]).sum())+1 for j in choices],
        selected=int(model._select_node(p[:,0,:],mask[:,0,:])[0]))
def certify(state,node,method):
    frozen.lazy.clear()
    mask=state.get_mask()
    ctr=[0]
    def branch(self,s,budget):
        ctr[0]+=1
        if ctr[0]>2000:return None
        return prune(self,s,budget)
    with patch.object(ref.Problem,'search',old if method=='base' else branch):
        passed=state._hard4_certify_one(0,node,mask)
        stats=frozen.lazy.STATS
        return dict(ok=bool(passed),masked=bool(mask[0,0,node]),visits=stats['search_nodes']if method=='base' else ctr[0],failed=stats['verification_failures'])
def device(out):
    out.mkdir()
    origin=E.parent/'outputs/wtc_autodl_split_20261221'
    info=json.loads((origin/'exception_052_addendum.json').read_text())
    ds=E/'wtc_four_20261221/frozen/n200.jsonl.gz'
    with gzip.open(ds)as f:row,=[u for u in map(json.loads,f)if u['i']==52]
    x=row['sample'];assert row['n']==200
    model,_,p,kw=frozen.setup(200)
    model.requires_grad_(False)
    weights=network(Scenario(200,34),6).state_dict()
    assert all(torch.equal(q,weights[k])for k,q in model.state_dict().items())
    fmts={'pd_pair_mask':torch.bool,'pickup_delivery_pairs':torch.long}
    batch=default_collate([{k:torch.tensor(t,dtype=fmts.get(k,torch.float32)) if isinstance(t,list)else t for k,t in x.items()}])
    obj=dict(dataset=sha(ds),id=row['scenario'],weight=historical(200,6)['sha256'],kw=kw,torch=torch.__version__)
    actions=[]
    for chip in ('amd','intel'):
        f=origin/f'progress_1222_1055/{chip}_diagnostic_052_DRL.json'
        d=json.loads(f.read_text());assert d['scenario']==row['scenario']
        best=d['best'];seq=best['actions'];actions.append(seq)
        ev=evaluate(x,seq,Scenario(200,34))
        a=referee.replay(x,seq,200,p)
        assert a['plan_sha']==info[chip+'_diagnostic']['plan_sha']==best['audit']['plan_sha']
        assert all(abs(a[k]-best['audit'][k])<1e-6 for k in a if k!='plan_sha')
        obj[chip]=dict(sha=sha(f),audit=a,rejected=ev['rejected_ids'])
    u,w=actions
    j=next(i for i,(a,b)in enumerate(zip(u,w))if a!=b)
    seq=u[:j];choices=[u[j],w[j]]
    assert seq[-1]==0 and 401 not in seq
    st=advance(batch,seq,kw)
    assert not st.has_open_started_orders().any() and not st.prev_a.item()
    obj.update(first_index=j,choices=choices,trips=int(st.used_vehicles.item()),
        checks={str(k):certify(st,k,'base') for k in choices})
    obj['results']=[]
    for dtype in [torch.float32,torch.float64]:
        for width in [1,2,3,4]:
            frozen.lazy.clear()
            obj['results'].append(ranks(model,batch,st,seq,choices,dtype,width))
    save(out/'device.json',obj)
    for r in obj['results']:print(r['dtype'],r['width'],r['selected'],r['diff'],r['rank'])
if __name__=='__main__':device(P/sys.argv[1])
