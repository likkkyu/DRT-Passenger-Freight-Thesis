from pathlib import Path
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
x,y=[pd.read_csv(p/'scene_means.csv') for p in [D,D/'no_idle']]
ix=sorted(set(x.scene)&set(y.scene))
b=np.random.default_rng(26121703).integers(0,len(ix),(20000,len(ix)))
out=[]
for name,df,k in [('original',x,'DRL'),('no_idle',y,'DRL'),('insertion',x,'I')]:
 a=df[(df.key==k)&(df.scene.isin(ix))]
 for m in ['both','all_pct','loss','net','money','money10','shared','p95_delay','ride10','extra_km']:
  pivot=a.pivot(index='scene',columns='policy',values=m).loc[ix]
  v=(pivot.J2-pivot.T10).values
  lo,hi=np.quantile(v[b].mean(1),[.025,.975])
  out.append(dict(method=name,n=len(ix),metric=m,T10=pivot.T10.mean(),J2=pivot.J2.mean(),delta=v.mean(),lo=lo,hi=hi))
pd.DataFrame(out).to_csv(D/'guard_effect.csv',index=False,float_format='%.9g')
