"""Paired exploratory summaries; scenario is the resampling unit, not a search seed."""
from paths import *
import pandas as pd,numpy as np
def read_csv(path):return pd.read_csv(path,float_precision='round_trip')
def budgets(out):
    p=read_csv(D/'diversity_a/paired.csv')
    a=read_csv(F/'runs.csv')
    d=read_csv(D/'diversity_a/diversity.csv')
    b=a[a.method!='DRL'].merge(d,on=['n','i','repeat','method','device'],validate='1:1')
    assert len(b)==8000 and (b.eligible==b['count']).all() and (b.unique==b.route).all()
    assert (p.devGA==p.devSA).all() and p.groupby(['n','i']).devSA.nunique().max()==1
    for method in ('GA','SA'):
        for i in ('eligible','total'):
            s=p[p.arm=='deadline'].set_index(['n','i','repeat'])[method if i=='total'else method.lower()].sort_index()
            t=a[a.method==method].set_index(['n','i','repeat'])[i].sort_index()
            assert s.equals(t)
    ans=[];cases=[]
    for n,g in p.groupby('n'):
        assert g.groupby(['arm','i']).size().eq(5).all()
        m=g.groupby(['i','arm'])[['GA','SA','gap','ga','sa','ga_time','sa_time']].mean().unstack('arm')
        for arm in ['deadline','paired','allmin','distinct']:
            for col in ['GA','SA','gap']:
                m[col,arm+'_post8']=m[col,arm]-m[col,'eight']
        assert len(m)==200
        device=g.groupby('i').devSA.first()
        rng=np.random.default_rng(261222180+int(n))
        selections={'all':m.index}
        if n==200:
            selections.update({'drop052':m.index[m.index!=52],**{k:device.index[device==k]for k in sorted(set(device))}})
        for tag,index in selections.items():
            h=m.loc[index];k=len(index)
            ix=rng.integers(k,size=(20000,k),dtype=np.int32)
            for arm in h['gap']:
                v=h['gap',arm].round(9).to_numpy()
                aa,bb=np.quantile(v[ix].mean(axis=1),[.025,.975])
                rec=dict(n=n,selection=tag,N=k,arm=arm,GA=h['GA',arm].mean(),SA=h['SA',arm].mean(),gap=v.mean(),lo=aa,hi=bb,
                    win=(v>0).sum(),tie=(v==0).sum(),loss=(v<0).sum())
                for col in ('ga','sa','ga_time','sa_time'):
                    rec[col]=h[col,arm].mean()if arm in h[col]else ''
                ans.append(rec)
                if tag=='all':
                    for i,vv in zip(index,v):cases.append(dict(n=n,i=i,device=device[i],arm=arm,GA=h.loc[i,('GA',arm)],SA=h.loc[i,('SA',arm)],gap=vv))
    table(out/'budget.csv',ans);table(out/'case.csv',cases)
    a=d.groupby(['n','method']).mean(numeric_only=True).reset_index()
    a.to_csv(out/'diversity.csv',index=False)
def bounds(out):
    p=read_csv(D/'path_a/paths.csv')
    f=read_csv(D/'path_a/bound.csv')
    v=read_csv(D/'verify_a/replay.csv')
    z=read_csv(D/'path_a/deterioration.csv.gz')
    assert len(z)==p.loss.sum()+p.up.sum()
    stats=[];ev=[];changes=[]
    for n,g in p.groupby('n'):
        h=f[f.n==n]
        st=dict(n=n,**{k:g[k].sum()for k in 'proposals loss one_loss expected_loss gain up a_up expected_up tie same_plan down'.split()},
            end_above=(g.end_score>g.best_score).sum(),same_plan_best=g.same_best.sum(),all_up=(g.up==g.a_up).sum(),
            end=g.end_temp.median(),lower=g.lower.max(),upper=g.upper.min(),p_floor=g.p_floor.max(),
            rank=h.rank_boundary.max(),winner=h.winner_boundary.max())
        for k in g.columns:
            if k.startswith(('T_','P_')):st[k]=(g[k]>0).sum()
        stats.append(st)
        for count in [0,1]:
            row=z[(z.n==n)&(z.fewer==count)];ds=row.delta
            ev.append(dict(n=n,fewer=count,events=len(ds),lo=ds.min(),median=ds.median(),hi=ds.max(),
                    T50=ds.median()/math.log(2),T10=ds.median()/math.log(10),actual=row.taken.sum(),prob_sum=row.probability.sum()))
    for r in source():
        if r['method']!='SA':continue
        n=r['n'];i=r['i'];k=r['repeat']
        if (n,i,k) not in set(map(tuple,v.loc[v.unknown==1,['n','i','repeat']].values.tolist())):continue
        q=eligible(r)
        x=z[(z.n==n)&(z.i==i)&(z['repeat']==k)]
        y=x[(x.fewer>0)&(x.u<np.exp(-(x.delta-75*x.fewer)/x['T']))].iloc[0]
        j=int(y.j);lo=max(u[2]for u in q[:j+1]);ref=max(u[2]for u in q)
        changes.append(dict(n=n,i=i,rep=k,j=j,delta=y.delta,T=y['T'],u=y.u,p575=y.probability,
                p500=math.exp(-(y.delta-75*y.fewer)/y['T']),served_prefix=lo,best=ref,
                lower_per_run=lo-ref,upper_per_run=n-ref))
    assert len(changes)==2
    table(out/'sensitivity.csv',stats);table(out/'scale.csv',ev);table(out/'exceptions.csv',changes)
if __name__=='__main__':
    out=fresh();budgets(out);bounds(out);print('OK')
