"""Protect an archived manifest before awarding any count gain. Strict time comparison."""
from replay import *
from deadlines import test
out=fresh()
src=read(E/'model_consistency_20261213/gap.json')
shift=read(E/'thesis_review_20261213/shift.json')
plans=[];details=[]
for x in src:
    if x['tol']==0:continue
    i=x['scene'];lim=x['lim'];s=sample(i);a=base(s);start=[z.start for z in a.rows]
    y,=[v for v in shift if v['mode']=='both' and v['lim']==lim and v['scene']==i]
    options=[]
    for j,r in enumerate(x['trips']):
        opt=[]
        for entry in r['sets']:
            items=set(entry['goods'])
            for (k,d),route in test(s,a,j,items,lim,0).items():
                q=replay(s,[route],[start[j]])
                assert set(q.g)==items
                opt.append((q.g,d,route))
        options.append(opt)
    for name,routes in [('seq',y['routes']),('enum',x['witness'])]:
        v=replay(s,routes,start)
        for down in set([0,lim,99]):
            best=None;winner=None
            for ls in itertools.product(*options):
                if any(z[1]>down+Z for z in ls):continue
                candidate={k:v0 for z in ls for k,v0 in z[0].items()}
                if len(candidate)!=sum(len(z[0]) for z in ls):continue
                keep=set(candidate)&v.g.keys()
                preserved={k for k in keep if max(candidate[k][3:])<=max(v.g[k][3:])+Z}
                timely=sum(max(z[3:])<=Z for z in candidate.values())
                # Prefer keeping the original IDs at equal/better lateness, then coverage, punctuality and lower maximum drop delay.
                key=(len(preserved),len(keep),len(candidate),timely,-max(z[1] for z in ls))
                if best is None or key>best:best=key;winner=[z[2]for z in ls]
            q=replay(s,winner,start)
            retained=set(q.g)&v.g.keys()
            assert all(t.seq==u.seq and u.end<=t.end+Z for t,u in zip(a.rows,q.rows))
            assert q.excess<=Z
            d=delta(a,q)
            assert d[:,0].min()>=-Z and d[:,:2].max()<=lim+Z and d[:,2].max()<=down+Z
            row=dict(i=i,b=lim,base=name,drop=down,before=v.n,before_ok=len(v.ok),
                kept=best[1],kept_late=best[0],after=best[2],after_ok=best[3],
                dropped=' '.join(map(str,sorted(v.g.keys()-retained))),added=' '.join(map(str,sorted(q.g.keys()-retained))),
                max_base=delta(a,v)[:,2].max(),max_after=d[:,2].max(),km=q.dist-v.dist,co=len(q.co))
            details.append(row);plans.append(dict(**row,routes=winner))
write(out,'replay.csv',details);save(out,'plans.json',plans);save(out,'inputs.json',files)
print(len(details))
