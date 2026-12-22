from explore import *
sys.path.insert(0,str(exp/'sz_time_20261212'))
from calibrate import a,measure,meta,od
import numpy as np,pandas as pd
old=read(exp/'sz_time_20261212/audit.json')
assert meta['sha256']==old['sha256']
z=measure(a)
x=z[(z.offset<=.1)&(z.km>=.5)&(z.km<=z.line*2.5)&(z.km*60<=100*z.time)].copy()
def design(x):return np.c_[np.ones(len(x)),x.km]
def fit(x):return np.linalg.lstsq(design(x),x.time,rcond=None)[0]
ans=read(exp/'sz_time_20261212/affine.json')
assert len(x)==322 and np.allclose(fit(x),ans['full'])
print('sources match, n, cars, beta:',len(x),x.car.nunique(),fit(x))
ids=np.array_split(np.random.default_rng(261212).permutation(sorted(x.car.unique())),5)
for key in ['cv5','pm']:
 y=x if key=='cv5' else x[x.start>=46800];pred=y.base.copy()
 if key=='cv5':
  for fold in ids:
   mask=x.car.isin(fold);pred.loc[mask]=design(x[mask])@fit(x[~mask])
 else:
  g=x[x.end<=46800];pred=design(y)@fit(g);print('time split shared cars',len(set(y.car)&set(g.car)))
 err=pred-y.time
 out=[len(y),y.car.nunique(),y.time.mean(),err.mean(),abs(err).mean(),(err.pow(2).mean())**.5,abs(err).quantile(.9),abs(err).sum()/y.time.sum()]
 assert np.allclose(ans[key][1:],out)
 print(key,out)
 for lo,hi in [(0,2),(2,5),(5,15)]:
  test=y.km.between(lo,hi);print('km',lo,hi,test.sum(),np.mean(abs(err[test])),np.mean(abs(y.base[test]-y.time[test])))
