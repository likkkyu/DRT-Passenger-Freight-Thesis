from pathlib import Path
import numpy as np,pandas as pd,hashlib,sys
g=Path(__file__).resolve().parent
src=Path(sys.argv[1])
b=src.read_bytes();sha=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
assert sha=='9f6331326e34f1e323b84fb91b781250c77a232c'
a=pd.read_csv(src).values.reshape(31,96,156)
assert np.isfinite(a).all() and a.min()>=0
print('git blob',sha,'SHA256',hashlib.sha256(b).hexdigest(), 'zero',np.mean(a==0))
# 10:00–16:00 planning horizon. Through 22:00 included for later returns.
t=a[:21,40:64,:]
print('10-16 positive records, by day',np.round((a[:,40:64,:]>0).mean((1,2)),3))
p=[]
for th in [.8,.9,.95,1.0]:
 h=(t>0).mean(axis=(0,1))>=th
 train=a[:21,40:88,h];hold=a[21:,40:88,h]
 med=np.nanmedian(np.where(train>0,train,np.nan),axis=0)
 ratios=med/np.where(hold>0,hold,np.nan)
 q=np.nanmedian(ratios,axis=2)
 print(th,sum(h),np.min((hold[:,:24]>0).sum(2)),np.round([q[:,:24].min(),q[:,:24].mean(),q[:,:24].max()],6))
 for j,r in enumerate(q):
  for k,x in enumerate(r):
   p.append(dict(day=22+j,slot=k,coverage=th,roads=int(sum(h)),valid=int(np.isfinite(ratios[j,k]).sum()),factor=x))
profile=pd.DataFrame(p);assert np.isfinite(profile.factor).all()
profile.to_csv(g/'profile.csv',index=False)
h=(t>0).mean(axis=(0,1))>=.90
obs=a[:,40:88,h]
obs=np.where(obs>0,obs,np.nan)
diagnostics=[]
for start in [0,10,14]:
 reference=np.nanmedian(obs[start:21],axis=0)
 ratios=np.nanmedian(reference/obs,axis=2)
 for j,r in enumerate(ratios):
  for slot,x in enumerate(r):diagnostics.append(dict(first=start+1,day=j+1,slot=slot,factor=x))
 print('reference starts at',start+1,'mean first 10, next 11, remaining 10',*[round(x[:,:24].mean(),5) for x in [ratios[:10],ratios[10:21],ratios[21:]]])
h=pd.DataFrame(diagnostics);h.to_csv(g/'window.csv',index=False)
assert np.allclose(h.query('first==1 and day>=22').factor,profile.query('coverage==0.9').factor)
