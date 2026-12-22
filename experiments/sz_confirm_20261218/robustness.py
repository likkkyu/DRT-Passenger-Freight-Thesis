"""Post-hoc five-fold out-of-fold mixed policy. Equal weight to each scene, resample within fold."""
import pandas as pd, numpy as np, json
from pathlib import Path
D=Path(__file__).resolve().parent
d=pd.read_csv(D/'scene_means.csv')
metrics=['both','loss','all_pct','net','money','extra_km','money10']
stats=[];pred=[]
for key in ['DRL','I']:
 x=d[d.key==key].sort_values('scene')
 z=np.stack([x[x.policy==h][metrics].values for h in ['T10','T20','T30','J2']],axis=1)
 assert z.shape==(55,4,7)
 rng=np.random.default_rng(26121808)
 folds=np.arange(55).reshape(11,5).T
 picks=np.stack([rng.choice(ids,(20000,11),replace=True) for ids in folds],1)
 picks=np.concatenate([folds[None],picks],0)
 means=np.stack([z[picks[:,f]].mean(1) for f in range(5)],1)
 train=(means.sum(1,keepdims=True)-means)/4
 w=np.full(train.shape[:2],np.nan)
 r=np.full_like(w,np.nan)
 for i in [0,1]:
  a,b,y=train[:,:,i,0],train[:,:,i+1,0],train[:,:,3,0]
  ok=(a-y)*(b-y)<=0
  ok=ok & np.isnan(w) & (a!=b)
  w[ok]=(y[ok]-b[ok])/(a[ok]-b[ok])
  r[ok]=i
 blend=np.where(r[:,:,None]==0,w[:,:,None]*means[:,:,0]+(1-w[:,:,None])*means[:,:,1],w[:,:,None]*means[:,:,1]+(1-w[:,:,None])*means[:,:,2])
 assert np.isfinite(blend[0]).all()
 for f in range(5):
  pred.append(dict(key=key,fold=f,lower=10+10*r[0,f],lower_weight=w[0,f],J2=means[0,f,3,0],Tmix=blend[0,f,0],delta_loss=means[0,f,3,1]-blend[0,f,1]))
 y=means[:,:,3].mean(1);t=blend.mean(1)
 for j,m in enumerate(metrics+['ratio_Tmix_over_J2']):
  value=y[:,j]-t[:,j] if j<len(metrics) else t[:,0]/y[:,0]
  lo,hi=np.nanquantile(value[1:],[.025,.975])
  stats.append([key,m,y[0,j] if j<len(metrics) else 1,t[0,j] if j<len(metrics) else value[0],value[0],lo,hi,np.isfinite(value[1:]).mean()])
s=pd.DataFrame(stats,columns=['arm','metric','J2','Tmix','estimate','lo','hi','support']);s.to_csv(D/'crossfit.csv',index=False)
pd.DataFrame(pred).to_csv(D/'folds.csv',index=False);print(s.round(5).to_string(index=False))
out=[]
for i in range(288,352):
 plans=json.load(open(D/f'plans/{i}.json'))
 for k,p in plans.items():
  def arcs(rs):return {(u,v) for route in rs for u,v in zip(route,route[1:])}
  raw=arcs(p['raw']);post=arcs(p['ref']);replan=arcs(p['buffer'])
  out.append(dict(scene=i,key=k,valid=not p['bad'],raw_arcs=len(raw),post=len(raw&post),final=len(raw&replan),replan_size=len(replan),post_size=len(post),p_to_b=len(post&replan)))
a=pd.DataFrame(out);a.to_csv(D/'arcs.csv',index=False)
for sub in [a[a.valid],a[a.scene.isin(d.scene)]]:
 for k,arm in [('I',sub[sub.key=='I']),('DRL',sub[sub.key!='I'])]:
  print(k,len(arm),arm[['raw_arcs','post','final','replan_size','post_size','p_to_b']].sum().values,(arm.final/arm.raw_arcs.replace(0,np.nan)).mean(),(arm.raw_arcs==0).sum())
print((1-.183712121/.415151515)*100,(1-1.18863636/1.31704545)*100)
