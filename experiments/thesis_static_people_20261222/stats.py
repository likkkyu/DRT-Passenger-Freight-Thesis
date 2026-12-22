from people import *
import numpy as np,pandas as pd
def summarise(out,formal,extra,pairs):
    out.mkdir()
    d=pd.concat([pd.read_csv(p/'runs.csv')for p in (formal,extra)])
    key=['pool','n','i','method','rep']
    risk=pd.read_csv(pairs/'risk.csv')
    s=d.merge(risk,on=key,validate='1:1')
    assert len(s)==9024 and (s.people_x==s.people_y).all()
    s=s.rename(columns={'people_x':'people'})
    assert (s.people>0).all()
    pairsraw=pd.read_csv(pairs/'pairs.csv')
    a=s.groupby(['pool','n','method','i']).mean(numeric_only=True).reset_index()
    totals=[];sizes=[];changes=[];summary=[];gap=[]
    def interval(v):
        return np.quantile(v,[.025,.975])
    @lru_cache(None)
    def boot(n,count):
        draws=np.random.default_rng(261222810+n).integers(0,count,size=(10000,count))
        w=np.empty((10000,count),dtype=float)
        for j,x in enumerate(draws):w[j]=np.bincount(x,minlength=count)
        return w
    def ratio(g,v,u):
        b=boot(int(g.n.iloc[0]),len(g))
        v=np.asarray(v);u=np.asarray(u)
        assert np.all(u>0)
        x=v.sum()/u.sum()
        r=b@v/(b@u);l,h=interval(r)
        return x,l,h
    for (pool,n,m),g in a.groupby(['pool','n','method']):
        assert len(g)==dict(formal=200,new12=12,dev32=32)[pool]
        sm=g.input1+g.input2;lg=g.input3+g.input4
        tag=dict(pool=pool,n=n,m=m,cases=len(g))
        assert all(sm>0) and all(lg>0)
        small=(g.served1+g.served2)/sm
        large=(g.served3+g.served4)/lg
        x,l,h=ratio(g,100*(large-small),np.ones(len(g)))
        sizes.append(dict(**tag,small=100*small.mean(),large=100*large.mean(),gap=x,low=l,high=h,
            **{f'pooled{j}':100*g[f'served{j}'].sum()/g[f'input{j}'].sum() for j in range(1,5)}))
        v=g.sum(numeric_only=True)
        z={k:v[k]/v.people for k in fields+['over20','over25','over29']}
        assert abs(z['ride']-sum(z[k]for k in ['direct','drive_extra','service_p','service_f','wait']))<1e-7
        totals.append(dict(**tag,pax=v.pax,persons=v.people,demand=v.pax_input,requested=v.people_input,
            orders_pct=100*v.pax/v.pax_input,persons_pct=100*v.people/v.people_input,
            avg_pax=g.pax.mean(),avg_persons=g.people.mean(),short=v.short_projection,pax_trips=v.pax_trips,
            **z,person_weighted_by_case=(g.ride/g.people).mean(),person_min=g.ride.mean()))
    z=pairsraw.groupby(['pool','n','first','second','i']).mean(numeric_only=True).reset_index()
    for (pool,n,m,k),g in z.groupby(['pool','n','first','second']):
        assert (g.common>0).all()
        tag=dict(pool=pool,n=n,first=m,second=k,cases=len(g))
        x=g.orders.round(7);y=g.people.round(7)
        same=(x*y>0);reverse=x*y<0
        b=(x==0)&(y!=0);c=(y==0)&(x!=0)
        form=dict(same=int(same.sum()),opposite=int(reverse.sum()),tie_orders=int(b.sum()),tie_people=int(c.sum()),tie_both=int(((x==0)&(y==0)).sum()))
        assert sum(form.values())==len(g)
        changes.append(dict(**tag,**form,people=g.people.mean(),orders=g.orders.mean(),lost=g.lost.mean(),gained=g.gained.mean(),common=g.common.mean()))
        for metric in ['orders','people','lost','gained','lost_orders','gain_orders','ride','drive_extra','service_p','service_f','wait','projection_delta','residual','longer','shorter','joint','freight_stop','pick','arrival']:
            divisor=g.common if metric not in ('orders','people','lost','gained','lost_orders','gain_orders')else np.ones(len(g))
            mid,lo,hi=ratio(g,g[metric],divisor)
            h=g[metric]/divisor
            avg,p,q=ratio(g,h,np.ones(len(g)))
            summary.append(dict(**tag,metric=metric,case_mean=avg,case_low=p,case_high=q,pooled=mid,low=lo,high=hi,
                    up=(h>1e-7).sum(),down=(h< -1e-7).sum()))
        for i,t in g[reverse|b|c].iterrows():
            gap.append(dict(**tag,i=int(t.i),orders=t.orders,people=t.people,lost=t.lost,gained=t.gained,opposite=int(t.people*t.orders<0)))
    for k,data in [('totals',totals),('group',sizes),('ranks',changes),('paired',summary),('cases',gap)]:table(out/(k+'.csv'),data)
    z.to_csv(out/'by_case.csv',index=False)
if __name__=='__main__':summarise(*(P/v for v in sys.argv[1:]))
