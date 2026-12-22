import sys
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'thesis_static_gradient_20261222'))
from lineage import *
out=P/sys.argv[1]
check(P in out.resolve().parents)
out.mkdir()
ar,_=legacy.init(VERSION,out)
checks={s.split('  ',1)[1]:s.split('  ',1)[0] for s in (HERE/'SHA256SUMS').read_text().splitlines()}
def file(name):
    p=HERE/name;check(sha(p.read_bytes())==checks[name]);return p
def rows(name):
    with file(name).open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
prior={tuple(int(v[k])for k in ('n','e','i','draw')):v for v in rows('retained/cases.csv')}
for n in [100,200]:
    xs=legacy.ds(num_samples=19,graph_size=n,seed=SEED)
    events={};records=[]
    for v in rows(f'act{n}/events.csv'):
        events.setdefault(tuple(int(v[k])for k in ('e','i','draw')),[]).append([int(v['order']),int(v['prev'])])
    for e in ([10,9]if n==100 else [6,7]):
        info=read(file(f'check{n}/info{e}.json'))
        check(info['seed']==SEED and info['h']==checkpoint(n,e)[1])
        for b in range(6):
            obj=read(file(f'check{n}/e{e}_{b}.json'))
            for draw,t in enumerate(obj['rolls']):
                for j,v in enumerate(t['records']):
                    i=b*3+j;check(fingerprint(xs[i])==v['id'])
                    records.append(dict(n=n,e=e,i=i,draw=draw,seed=t['seed'],actions=v['actions'],events=events.get((e,i,draw),[]),prior=prior[n,e,i,draw],id=v['id'],p=info['profile']))
    save(out/f'x{n}.json',[{k:q.tolist()for k,q in a.items()if torch.is_tensor(q)}for a in list(xs)[:18]])
    save(out/f'a{n}.json',records)
    print(n,len(records),flush=True)
