from analysis import *
from itertools import chain
families=['T','M','F','J']
arms={'T':sets['T'],**{g:[g+'2_'+str(i) for i in range(8,21,2)] for g in 'MFJ'}}
names=sum(arms.values(),[])
def table():
 a=[]
 ids=sorted(int(f.stem) for f in Path('supp').glob('*.gz'))
 assert len(ids)==95
 for i in ids:
  d={}
  for mode in ['fresh','supp']:
   for z in json.load(gzip.open(Path(mode)/f'{i:03}.gz')):
    k=z['policy'];j=z['rep']
    if k not in names:continue
    assert (j,k) not in d
    assert z['reserve']==int(k[1:] if k.startswith('T') else k.split('_')[1])
    assert z['scene']==i and z['net']==z['loss']-z['gain'] and z['accepted']==len(z['choices'])
    d[j,k]=[z[c] for c in cols]
  assert len(d)==30*len(names)
  a.append([[d[j,k] for k in names] for j in range(30)])
 x=np.array(a)
 assert np.isfinite(x).all()
 assert np.all(x[:,:,:,5]+x[:,:,:,2]==(x[:,:,0,5]+x[:,:,0,2])[:,:,None])
 return x,ids
def choose(t,g,q):
 ix=np.array([names.index(k) for k in arms[g]])
 u=t[:,ix,0];target=q*t[:,0,0]
 hit=(u[:,:-1]>=target[:,None])&(u[:,1:]<=target[:,None])&(np.diff(u)<0)
 L=hit.argmax(1);R=L+1;s=np.arange(len(t))
 l=u[s,L];r=u[s,R];p=(target-r)/np.where(l>r,l-r,1)
 p[~hit.any(1)]=np.nan
 return ix[L],ix[R],p
def apply(test,rule):
 a,b,p=rule;ii=np.arange(len(p))
 return test[ii,a]*p[:,None]+test[ii,b]*(1-p[:,None])
def score(y,base):
 return np.column_stack([y[:,:5],100*y[:,5]/y[:,6],100*y[:,7]/y[:,8],100*y[:,0]/base])
def boot(x,seed,n=10000):
 m,nr,k,d=x.shape
 rng=np.random.default_rng(seed)
 I=rng.integers(m,size=(n,m,1))
 parts=[x.mean((0,1))[None]]
 for i in range(0,n,100):
  idx=(I[i:i+100]*nr+rng.integers(nr,size=(100,m,nr))).reshape(100,-1)
  parts.append((np.stack([np.bincount(w,minlength=m*nr) for w in idx])@x.reshape(m*nr,-1)/(m*nr)).reshape(100,k,d))
 return np.concatenate(parts)
metrics=['both','loss','net','money','money10','pax_pct','over_pct','share']
def run():
 x,ids=table();out=[];log=[]
 grid=pd.DataFrame(score(x.mean((0,1)),x[:,:,0,0].mean()),index=names,columns=metrics)
 grid.to_csv('grid.csv')
 def report(kind,q,g,y):
  for metric,v in zip(metrics,y.T):
   good=np.isfinite(v[1:]);ci=[np.nan]*2
   if np.isfinite(v[0]) and good.mean()>=.95:ci=np.quantile(v[1:][good],[.025,.975])
   out.append((kind,q,g,metric,v[0],*ci,good.mean()))
 def record(q,g,fold,rule):
  l,r,p=rule
  log.append([q,g,fold,names[l[0]],names[r[0]],p[0],1-p[0]])
 full=boot(x,261212)
 folds=[boot(x[f::5],261212+f+1) for f in range(5)]
 total=sum(folds)/5
 assert np.allclose(full[0],total[0])
 for q in targets:
  for method in ['aligned','cv']:
   val={}
   for g in families:
    if method=='aligned':
     rule=choose(full,g,q);record(q,g,-1,rule)
     v=score(apply(full,rule),full[:,0,0])
     assert np.nanmax(abs(v[:,-1]-100*q),initial=0)<1e-7
    else:
     preds=[]
     for f,t in enumerate(folds):
      train=sum(folds[h] for h in range(5) if h!=f)/4
      rule=choose(train,g,q);record(q,g,f,rule)
      preds.append(apply(t,rule))
     v=score(sum(preds)/5,total[:,0,0])
    val[g]=v;report(method,q,g,v)
   for g in 'TMF':report(method,q,'J-'+g,val['J']-val[g])
 pd.DataFrame(log,columns=['target','family','fold','left','right','p_left','p_right']).to_csv('supp_weights.csv',index=False)
 pd.DataFrame({'scene':ids,'test_fold':np.arange(len(ids))%5}).to_csv('folds.csv',index=False)
 df=pd.DataFrame(out,columns=['kind','goal','policy','metric','mean','lo','hi','support'])
 df.to_csv('supp_estimates.csv',index=False)
 print(grid[['both','loss','share']].round(4).to_string())
 print(df[(df.goal==.85)&df.metric.isin(['loss','share'])].round(5).to_string(index=False))
if __name__=='__main__': run()
