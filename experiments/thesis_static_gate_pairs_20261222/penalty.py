from readback import *
from model import legacy
from diagnostic import certify,advance
from engine import default_collate
import gzip
def main(out,dirs):
    out.mkdir()
    data={};rows=[];picked=[]
    for folder in dirs:
        for path in folder.glob('r*.json'):
            v=read(path);r=v['trace']['rows'][0]
            assert v['error'] is None
            data[v['n'],v['e'],v['i'],v['variant']]=r
    assert len(data)==96
    for n,eps in W.items():
        path=next(E.parent/f for f in read(E/'thesis_stage1_20261221/frozen.json') if f.endswith(f'/serial/n{n}.json'))
        p=read(path)['profile']
        for e in eps:
            assert p==read(file(E/'thesis_static_gradient_20261222',f'check{n}/info{e}.json'))['profile']
            for i in range(12):
                a,b=(data[n,e,i,v] for v in ('base','prune'))
                scalar=lambda r,alpha:legacy(r,p)+(alpha-575)*r['rejected']
                key=lambda r:(-r['pax'],r['rejected'],-r['cargo_ontime'],r['trips'],r['km'])
                choice={str(w):int(scalar(b,w)<scalar(a,w)) for w in (500,575,620)}
                best=(a,b)[choice['575']]
                items=lambda r:set(r['ride_minutes'])
                other=(a,b)[int(key(b)<key(a))]
                rows.append(dict(n=n,e=e,i=i,J_base=scalar(a,575),J_prune=scalar(b,575),**choice,
                    switched=int(len(set(choice.values()))>1),lex=int(key(b)<key(a)),
                    less_pax=int(best['pax']<other['pax']),less_total=int(best['rejected']>min(a['rejected'],b['rejected'])),
                    less_ontime=int(best['cargo_ontime']<max(a['cargo_ontime'],b['cargo_ontime'])),
                    lost=len(items(a)-items(best)),lost_lex=len(items(a)-items(other)),pax_gain=other['pax']-best['pax'],
                    total_gain=best['rejected']-other['rejected'],ontime_gain=other['cargo_ontime']-best['cargo_ontime']))
    table(out/'orders.csv',rows)
    with gzip.open(E/'wtc_four_20261221/frozen/n200.jsonl.gz')as f:x,=[v['sample']for v in map(json.loads,f)if v['i']==52]
    d=read(E.parent/'outputs/wtc_autodl_split_20261221/progress_1222_1055/amd_diagnostic_052_DRL.json')
    fmts={'pd_pair_mask':torch.bool,'pickup_delivery_pairs':torch.long}
    b=default_collate([{k:torch.tensor(t,dtype=fmts.get(k,torch.float32))if isinstance(t,list)else t for k,t in x.items()}])
    m,_,_,kw=frozen.setup(200)
    st=advance(b,d['best']['actions'][:182],kw)
    save(out/'top.json',{str(j):{v:certify(st,j,v)for v in ('base','prune')}for j in (116,94,111)})
if __name__=='__main__':main(P/sys.argv[1],[P/k for k in sys.argv[2:]])
