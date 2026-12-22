from conclude import *
import numpy as np,pandas as pd
def main(out):
    x=pd.read_csv(D/'check_b/plans.csv')
    assert not x.duplicated(['n','i','tag','stage']).any()
    val='trips km energy peak timely minutes moved co post kgkm mixed buskm'.split()
    ag=x.groupby(['stage','n','tag'])[val].sum()
    ag.to_csv(out/'totals.csv')
    summary=[];paired=[]
    for n in (100,200):
        idx=np.random.default_rng(261222200+n).integers(32,size=(20000,32))
        for stage in ('first','expanded','final'):
            v=x[(x.stage==stage)&(x.n==n)].set_index(['tag','i'])
            for a,b in [('initial','pure'),('pure','guard'),('pure','original'),('pure','guard_load'),('guard','guard_load'),('guard','guard_flex')]:
                u=v.loc[a].sort_index();t=v.loc[b].sort_index()
                meta=dict(n=n,stage=stage,base=a,alt=b)
                for field in [*val,'util']:
                    diff=(t[field]-u[field]).to_numpy()
                    assert len(diff)==32
                    lo,hi=np.quantile(diff[idx].mean(axis=1),[.025,.975])
                    summary.append(dict(**meta,field=field,total=diff.sum(),mean=diff.mean(),lo=lo,hi=hi,
                        negative=(diff< -1e-7).sum(),positive=(diff>1e-7).sum(),tied=(abs(diff)<=1e-7).sum()))
                for i in range(32):
                    paired.append(dict(**meta,i=i,**{k:t.loc[i,k]-u.loc[i,k]for k in [*val,'util']}))
    table(out/'diff.csv',summary);table(out/'paired.csv',paired)
    log=[]
    for n in [100,200]:
        for i in range(32):
            z={}
            for name,stage in [('first','first'),('middle','expanded'),('tight','final'),('final','final')]:
                a,q=(final_data if name=='final' else data)(n,i,stage)
                g=q['groups']
                for arm in ['initial','pure','original','guard']:z[name+'_'+arm]=g[arm]['trips']
                if name=='final':
                    dst='revision_a'if (D/'revision_a'/f'{n}_{i:02d}.json').is_file()else 'final_a' if (D/'final_a'/f'{n}_{i:02d}.json').is_file()else 'expanded_a'
                    z['solution']=dst
                    z['route_dir']=dst+'/routes' if (D/dst/'routes'/f'{n}_{i:02d}.json').exists()else 'route'+str(n)
                    assert a==read(D/z['route_dir']/f'{n}_{i:02d}.json')and q==read(D/dst/f'{n}_{i:02d}.json')
            log.append(dict(n=n,i=i,**z))
    table(out/'trace.csv',log)
    jobs=[]
    for src in ['pools_b','ceiling_a','counter_a','escape_a','long_a','tight_a','four_a']:
        df=pd.read_csv(D/src/'jobs.csv')
        if 'arm' not in df:df['arm']='pure'
        if 'steps'not in df:
            df['steps']=np.where(df.success==1,df['first']+1,18000 if src=='long_a'else 4800)
        for (n,arm),v in df.groupby(['n','arm']):
            jobs.append(dict(source=src,n=n,arm=arm,jobs=len(v),steps=v.steps.sum(),seconds=v.secs.sum(),calls=v.calls.sum()))
    table(out/'budget.csv',jobs);print('verified',len(log),len(summary))
if __name__=='__main__':main(fresh())
