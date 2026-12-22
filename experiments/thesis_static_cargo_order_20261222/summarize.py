from source import *
import pandas as pd
import numpy as np
def ci(d):
    x=np.array(d)
    indices=np.random.default_rng(26122216).integers(0,len(x),size=(20000,len(x)))
    low,high=np.quantile(x[indices].mean(axis=1),[.025,.975])
    return dict(avg=x.mean(),low=low,high=high,wins=int((x>1e-8).sum()),losses=int((x< -1e-8).sum()))
def main(out):
    read=lambda x:pd.read_csv(D/(x+'.csv'))
    a=read('run_a/runs');b=read('run_b/runs')
    assert len(b)==3*(399*11+128) and b.unresolved.sum()==0
    assert a.unresolved.sum()==1 and a.query('unresolved>0').i.item()==94
    assert a.drop(columns='unresolved').equals(b[a.columns].drop(columns='unresolved'))
    assert sha(D/'run_a/per.csv')==sha(D/'run_b/per.csv')
    keys=['batch','n','i','model','rep','mode']
    b=b.merge(read('more_a/guarded'),on=keys+['gain'],validate='one_to_one')
    assert len(a)==len(b)
    b['both_after']=b.prior+b.both
    b['more_km']=b.km_saved< -1e-8
    b['increased']=b.gain>0
    b['improved_both']=b.both>0
    b['improved_both_pick']=b.no_later_pick>0
    assert (b.both<=b.gain).all() and (b.both>=0).all()
    g=b.groupby(['batch','n','i','mode','model']).mean(numeric_only=True).drop(columns=['rep'])
    g.to_csv(out/'scene.csv')
    g.groupby(['batch','n','mode','model']).mean().to_csv(out/'means.csv')
    contrasts=[];decomp=read('run_b/per')
    decomp.groupby(['batch','n','first','other']).mean(numeric_only=True).drop(columns='i').to_csv(out/'delay.csv')
    for (batch,n,first,other),z in decomp.groupby(['batch','n','first','other']):
        z=z.set_index('i').sort_index()
        info=dict(batch=batch,n=n,first=first,other=other,count=len(z))
        for mode in ['early','punctual','resource_free']:
            m=g.xs((batch,n,mode),level=['batch','n','mode'])
            left=m.xs(first,level='model')
            right=m.xs(other,level='model')
            assert left.index.equals(right.index) and left.index.equals(z.index)
            assert np.allclose(left.prior-right.prior,z.delta_ontime_common+z.delta_ontime_unique)
            for col in ['prior','after','both_after','gain','both','no_later_pick','no_more_stops']:
                contrasts.append(dict(**info,mode=mode,metric=col,**ci(left[col]-right[col])))
            for col in ['gain','both','mixed_gain']:
                contrasts.append(dict(**info,mode=mode,metric='first_'+col,**ci(left[col])))
        for k in ['delta_ontime_common','delta_ontime_unique','late_pickup','late_travel','late_pax_service','late_cargo_service','late_wait','delta_late_min_common','delta_late_min_unique']:
            contrasts.append(dict(**info,mode='raw',metric=k,**ci(z[k])))
    table(out/'differences.csv',contrasts)
if __name__=='__main__':main(fresh())
