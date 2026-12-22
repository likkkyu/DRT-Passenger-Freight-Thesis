"""Secondary predictive check on occupied OD journeys, grouped exactly as in calibrate.py."""
from pathlib import Path
from calibrate import a,clean,measure,out,metrics,np,json
x=clean(measure(a))
def fit(z):
    slope,const=np.polyfit(z.km,z.time,1)
    assert slope>0 and const>=0
    return [const,slope]
def forecast(z,v):
    c,k=fit(z);return c+k*v.km
ids=np.random.default_rng(261212).permutation(sorted(x.car.unique()))
pred=x.base.copy()
for test in np.array_split(ids,5):
    mask=x.car.isin(test);pred.loc[mask]=forecast(x[~mask],x[mask])
l=x[x.end<=46800];r=x[x.start>=46800]
ans=dict(full=fit(x),earlier=fit(l),cv5=metrics(x,pred,'affine'),pm=metrics(r,forecast(l,r),'pm'),coverage=[x.km.min(),x.km.max()])
print(ans)
(out/'affine.json').write_text(json.dumps(ans,indent=2,default=float))
ratio=x.time/forecast(x,x)
ans['residual_cv']=ratio.std(ddof=1)/ratio.mean()
rng=np.random.default_rng(261212)
for s,df,yhat in [('cv',x,pred),('pm',r,forecast(l,r))]:
    gain=abs(yhat-df.time)-abs(df.base-df.time)
    w=gain.groupby(df.car).agg(['sum','size']).to_numpy()
    draws=w[rng.integers(0,len(w),(10000,len(w)))].sum(1)
    ans[s+'_mae_delta']=[gain.mean(),*np.quantile(draws[:,0]/draws[:,1],[.025,.975])]
(out/'affine.json').write_text(json.dumps(ans,indent=2,default=float))
