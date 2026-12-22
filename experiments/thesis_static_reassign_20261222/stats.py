from locked import *
import numpy as np, pandas as pd
KEY=['batch','n','i','m','j']
def load(f,path=D):
    p=path/(f+'.csv')
    return pd.read_csv(p)if p.stat().st_size else pd.DataFrame()
def complete(f,path=D):
    return pd.concat([load(f,path),load('add_a/'+f)],ignore_index=True)
def unique(df,keys):
    assert not df.duplicated(keys).any()
def effect(a,block=None):
    r=np.random.default_rng(26122217);x=np.asarray(a)
    if block is None:block=np.zeros(len(x))
    draws=np.zeros(20000)
    for k in sorted(set(block)):
        v=x[np.asarray(block)==k]
        draws+=v[r.integers(0,len(v),size=(20000,len(v)))].sum(axis=1)/len(x)
    l,u=np.quantile(draws,[.025,.975])
    return dict(n_pair=len(x),difference=x.mean(),low=l,high=u,positive=(x>1e-8).sum(),negative=(x< -1e-8).sum())
def formal(out):
    f=load('full_a/runs')
    unique(f,['n','i','method','repeat'])
    assert f.groupby(['n','i']).size().eq(11).all() and f.groupby(['n','i']).device.nunique().eq(1).all()
    assert f.submit_s.le(f.cap_s).all()
    f['rate']=100*f.total/f.n;f['over']=f.elapsed_s-f.cap_s
    cols=['rate','total','pax','cargo','ontime_cargo','cargo_late_min','trips','km','energy','J']
    by=f.groupby(['n','method','i'])[cols].mean()
    by.to_csv(out/'formal_scene.csv')
    by.groupby(['n','method']).mean().to_csv(out/'formal.csv')
    f.groupby(['n','method']).agg(runs=('total','size'),budget=('cap_s','mean'),wall=('elapsed_s','mean'),cpu_hours=('cpu_s',lambda s:s.sum()/3600),
        max_over=('over','max'),late_process=('over',lambda s:(s>0).sum()),late_candidate=('late','sum'),submit_max=('submit_s','max'),eligible=('eligible','mean'),unique=('unique','mean')).to_csv(out/'time.csv')
    f.groupby(['n','device','method'])[cols+['elapsed_s','eligible','unique']].mean().to_csv(out/'devices.csv')
    metrics=[]
    for n in [25,50,100,200]:
        base=by.loc[(n,'DRL')]
        device=f.query("n==@n and method=='DRL'").set_index('i').loc[base.index,'device'].values
        for m in ('GA','SA'):
            alt=by.loc[(n,m)];diff=base-alt
            for k in cols:
                p=effect(diff[k],device)
                metrics.append(dict(n=n,other=m,metric=k,drl=base[k].mean(),other_mean=alt[k].mean(),
                       **effect(diff[k]),strat_low=p['low'],strat_high=p['high'],higher_total_fewer_punctual=((diff.total>0)&(diff.ontime_cargo<0)).sum()))
    table(out/'formal_diff.csv',metrics)
def assignment(out):
    plans=complete('screen_a/plans');unique(plans,KEY)
    assert len(plans)==4528
    covers=pd.concat([complete(f+'/covers')for f in ('cover_a','split_a')],ignore_index=True)
    unique(covers,KEY+['mode','deleted'])
    sel=covers[covers.resource==1].sort_values(['number','km','energy','deleted'],ascending=[False,True,True,True]).drop_duplicates(KEY+['mode'])
    full=plans.merge(pd.DataFrame(dict(mode=[a+'_'+b for a in ('allow','empty')for b in ('early','pick','drop','punctual')])),how='cross')
    full=full.merge(sel,how='left',on=KEY+['mode'],validate='one_to_one')
    vals=['number','moved','joint','timely','joint_ok','more_stops','later_pick','later_drop','gain','minutes','km','energy','hosts']
    full[vals]=full[vals].fillna(0.)
    full['changed']=(full.number>0).astype(int)
    full['trips']=full.pure+full.receivers;full['trips_after']=full.trips-full.number
    w=full.pivot(index=KEY,columns='mode',values='number')
    for a in ['empty','allow']:
        for q in ['pick','drop']:assert ((w[a+'_early']<=w[a+'_'+q])&(w[a+'_'+q]<=w[a+'_punctual'])).all()
    for q in ['early','pick','drop','punctual']:assert (w['empty_'+q]<=w['allow_'+q]).all()
    full.loc[full.number>0].to_csv(out/'selected.csv',index=False)
    full.groupby(['batch','n','m','mode'])[['changed','trips','trips_after','pure','goods']+vals].sum().to_csv(out/'totals.csv')
    scene=full.groupby(['batch','n','i','m','mode'])[['changed','trips','trips_after','pure','goods']+vals].mean()
    scene.groupby(['batch','n','m','mode']).mean().to_csv(out/'mean.csv')
    pairs=[]
    for (batch,n,mode),v in scene.groupby(['batch','n','mode']):
        for first,other in ([('DRL','GA'),('DRL','SA')]if batch=='formal' else [('e10','e9')if n==100 else('e7','e6')]):
            a=v.xs(first,level='m');b=v.xs(other,level='m')
            for k in ('number','trips','trips_after','moved','joint'):
                pairs.append(dict(batch=batch,n=n,mode=mode,first=first,other=other,metric=k,left=a[k].mean(),right=b[k].mean(),**effect(a[k]-b[k])))
    table(out/'pairs.csv',pairs)
def actions(out):
    q=complete('run_b/runs',PREV)
    p=complete('more_a/guarded',PREV)
    types=complete('types_c/types',PREV).rename(columns={'rep':'j'})
    dd=complete('run_b/per',PREV)
    dd.groupby(['n','first','other']).mean(numeric_only=True).drop(columns='i').to_csv(out/'time_split.csv')
    j=q.rename(columns={'model':'m','rep':'j'}).merge(p.rename(columns={'model':'m','rep':'j'}),on=KEY+['mode','gain'],validate='one_to_one')
    assert len(j)==13584 and not j.unresolved.sum()
    j.groupby(['batch','n','m','mode'])[['prior','gain','after','both','mixed_gain']].mean().to_csv(out/'within.csv')
    types.groupby(['batch','n','m','stage']).mean(numeric_only=True).drop(columns=['i','j']).to_csv(out/'mix.csv')
    v=complete('move_a/summary')
    v.merge(types.query("stage=='before'"),on=KEY,validate='one_to_one')
    s=v.merge(j.query("mode=='early'")[KEY+['both']],on=KEY,validate='one_to_one')
    assert len(s)==4528 and (s.raw+s.both==s.prior).all()
    v.groupby(['batch','n','m']).mean(numeric_only=True).drop(columns=['i','j']).to_csv(out/'single.csv')
    waits=load('wait_a/paired')
    assert len(waits)==9056
    waits.groupby(['batch','n','m','rule']).mean(numeric_only=True).drop(columns=['i','j']).to_csv(out/'waiting.csv')
if __name__=='__main__':
    out=fresh();formal(out);assignment(out);actions(out)
