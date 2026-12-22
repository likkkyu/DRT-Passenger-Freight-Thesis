"""Check the first different decision with identical state, weights and logits."""
from diagnostic import *
import itertools
from readback import read,table
def check_pair(net,x,n,a,b):
    j=next((j for j,(t,z)in enumerate(itertools.zip_longest(a,b)) if t!=z),None)
    if j is None:return None
    seq=a[:j];assert seq==b[:j]
    batch=default_collate([x]);st=advance(batch,seq)
    frozen.lazy.clear()
    emb=net.embedder(net._init_embed(batch),pd_pair_mask=net._build_pd_pair_mask(batch))[0]
    fixed=net._precompute(emb)
    p,mask,_=net._get_log_p(fixed,st,consecutive_depot=torch.tensor([int(bool(seq) and seq[-1]==0)]))
    p=p[0,0];u=a[j];v=b[j]
    assert not bool(mask[0,0,u]) and not bool(mask[0,0,v])
    row=dict(j=j,prev=seq[-1]if j else 0,base=u,prune=v,old_score=float(p[u]),new_score=float(p[v]),
        old_rank=int((p>p[u]).sum())+1,new_rank=int((p>p[v]).sum())+1)
    for name,node in [('old',u),('new',v)]:
        for way in ('base','prune'):
            d=certify(st,node,way)
            row.update({name+'_'+way+'_'+k:w for k,w in d.items()})
    return row
def main(inp,out,dirs):
    out.mkdir()
    raw={}
    for d in dirs:
        for path in d.glob('r*.json'):
            z=read(path)
            key=tuple(z[k]for k in ('n','e','i','variant'))
            assert key not in raw and not z['error']
            raw[key]=z['trace']['actions'][0]
    assert len(raw)==96
    rows=[];same=[]
    for n in W:
        data=torch.load(inp/f'n{n}.pt',map_location='cpu',weights_only=True)
        for e in W[n]:
            model=network(Scenario(n,(n+5)//6),e).eval().requires_grad_(False)
            model.set_decode_type('greedy')
            for i in range(12):
                pt=dict(n=n,e=e,i=i)
                diff=check_pair(model,data[i],n,raw[n,e,i,'base'],raw[n,e,i,'prune'])
                if diff:rows.append(dict(**pt,**diff))
                else:same.append(pt)
            print(n,e,len(rows),len(same),flush=True)
    table(out/'steps.csv',rows);save(out/'unchanged.json',same)
if __name__=='__main__':main(P/sys.argv[1],P/sys.argv[2],[P/d for d in sys.argv[3:]])
