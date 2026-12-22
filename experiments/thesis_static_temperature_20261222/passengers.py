"""Compare terminal feasible alternatives on passenger identities. Never overwrite the solver's choice."""
from paths import *
def main(out):
    import pandas as pd
    data={(int(r['n']),int(r['i']),r['method'],int(r['repeat'])):r for r in rows(F/'runs.csv')}
    files=collections.defaultdict(list)
    for name,h in read(F/'inputs.json').items():
        f=ROOT/name
        if f.parent.parent.name=='raw' and f.parent.name.isdigit() and len(f.stem.split('_'))==3:
            a,m,j=f.stem.split('_')
            if m in ('GA','SA','DRL'):files[int(f.parent.name)].append((f,h,int(a),m,int(j)))
    pairs=[];results=[]
    for n in sorted(files):
        samples=ex.dataset(n)
        runs={}
        for f,h,i,m,j in files[n]:
            raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==h
            rr=json.loads(raw);v=data.pop((n,i,m,j));r=rr['best'];a=r['audit']
            assert rr['scenario']==v['scenario']==samples[i]['scenario'] and a['plan_sha']==v['plan_sha']
            people={q:round(b*15)for q,b in enumerate(samples[i]['sample']['demand_passenger'][:n],1)if b>0}
            serve={k for k in r['actions']if 1<=k<=n}
            assert serve=={k-n for k in r['actions']if n<k<=2*n}
            ids=serve&people.keys()
            assert len(ids)==a['passenger'] and len(serve)==a['total'] and len(people)==a['pn']
            assert abs(r['score']-float(v['J']))<.001
            runs[i,m,j]=dict(ids=ids,persons=sum(people[q]for q in ids),J=r['score'],J2=float(v['J']),total=a['total'],
                pax=len(ids),cargo=a['cargo'],timely=a['ontime_cargo'],trips=a['trips'],km=a['km'],energy=a['energy'],late=a['cargo_late_min'])
            results.append(dict(n=n,i=i,method=m,repeat=j,orders=len(ids),pax_input=len(people),
                persons=runs[i,m,j]['persons'],people_input=sum(people.values())))
        for i in range(200):
            for j in range(5):
                for a,b in [('GA','SA'),('DRL','GA'),('DRL','SA')]:
                    x,y=runs[i,a,j if a!='DRL'else 0],runs[i,b,j]
                    win,lose=(x,y)if x['J']<=y['J']else (y,x)
                    tie=int(x['J']==y['J'])
                    w='tie'if tie else a if win is x else b
                    assert win['total']>=lose['total']
                    delta={q:win[q]-lose[q]if not tie else 0 for q in win if q!='ids'}
                    pairs.append(dict(n=n,i=i,repeat=j,methods=a+'_'+b,winner=w,tie=tie,
                        robust=int(not tie and win['J2']<lose['J2']),equal=int(x['total']==y['total']),
                        fewer=int(delta['pax']<0),less_people=int(delta['persons']<0),less_timely=int(delta['timely']<0),
                        lost=0 if tie else len(lose['ids']-win['ids']),gained=0 if tie else len(win['ids']-lose['ids']),
                        subset=int(not tie and win['ids']<lose['ids']),**delta))
    assert not data and len(pairs)==12000 and len(results)==8800
    table(out/'pairs.csv',pairs);table(out/'persons.csv',results)
    df=pd.DataFrame(pairs);df['any_missing']=df.lost.gt(0).astype(int)
    df['inverted']=(df.tie+df.robust==0).astype(int)
    df['same_count_missing']=(df.pax.eq(0)&df.lost.gt(0)).astype(int)
    keys='tie inverted fewer less_people any_missing same_count_missing subset less_timely'.split()
    summary=[]
    for (n,m),g in df.groupby(['n','methods']):
        for k,h in [('all',g),('equal',g[g.equal==1]),('more',g[g.equal==0])]:
            summary.append(dict(n=n,methods=m,contrast=k,pairs=len(h),cases=h.i.nunique(),**{q:h[q].sum() for q in keys},
                **{q+'_cases':h[h[q]==1].i.nunique() for q in keys}))
    table(out/'summary.csv',summary)
    pd.DataFrame(results).groupby(['n','method'])[['orders','pax_input','persons','people_input']].mean().to_csv(out/'means.csv')
    print(len(results),len(pairs))
if __name__=='__main__':main(fresh())
