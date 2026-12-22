"""Count every saved mainline decoder output. Never infer raw logits or padding from exported actions."""
from pathlib import Path
import sys,json,hashlib,csv,collections
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'thesis_static_trip_ceiling_20261222'))
from core import cases,freeze,trips,sha,check,table,rows
def main(out):
    freeze()
    counts=[];stats=[]
    for src in ('dev','formal'):
        f=D.parent/'thesis_static_score_replay_20261222'/src/'runs.csv'
        ref={(int(a['n']),int(a['i']),a['method'],int(a['rep'])):a for a in rows(f)}
        for n,i,x,g in cases(src):
            for (name,j),v in g.items():
                if name!='DRL' and not name.startswith('e'):continue
                a=v['actions']
                q=ref[n,i,name,j]
                check(hashlib.sha256(json.dumps(a).encode()).hexdigest()==q['actions_sha256'],'actions')
                r=list(trips(n,a));done=sum(len(t)//2 for t in r)
                ids=[k for t in r for k in t if k<=n]
                check(done==len(set(ids))==int(q['completed']),'check')
                counts.append(dict(src=src,n=n,model=name,i=i,trips=len(r),done=done,reject=a.count(2*n+1),
                    missing=n-done-a.count(2*n+1),short=sum(len(t)<8 for t in r),zeros=sum(x==y==0 for x,y in zip(a,a[1:]))))
    for key in sorted({(v['src'],v['n'],v['model']) for v in counts}):
        r=[v for v in counts if (v['src'],v['n'],v['model'])==key]
        stats.append(dict(src=key[0],n=key[1],model=key[2],cases=len(r),**{k:sum(v[k] for v in r) for k in list(r[0])[4:]}))
    table(out/'actions.csv',counts);table(out/'summary.csv',stats)
    print(stats)
if __name__=='__main__':
    d=D/sys.argv[1]
    check(d.parent==D and not d.exists(),'new')
    d.mkdir()
    main(d)
