"""Prespecified scene contrasts and transparent sensitivity subsets."""
from pathlib import Path
import gzip,json
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
A=['I','1234','4321','8765'];K=['B','T10','T20','T30','J2']
plans=[];observations=[];common=[];same=[];coverage=[]
for i in range(288,352):
 ps=json.loads((D/f'plans/{i}.json').read_text())
 assert set(ps)==set(A)
 sets=[{u for r in x['buffer'] for u in r if u<=50} for x in ps.values() if not x['bad']]
 if len(sets)==4:
  common.append(i)
  if all(z==sets[0] for z in sets):same.append(i)
 z=json.load(gzip.open(D/f'results/{i}.gz'))
 assert len(z)==len(sets)*80
 rows={(r['key'],r['rep'],r['policy']):r for r in z};assert len(rows)==len(z)
 for k,x in ps.items():
  n=x['passengers'];m=x['after']['completed'];ok=not x['bad']
  orig=set(tuple(t) for t in x['ref']);final=set(tuple(t) for t in x['buffer'])
  plans.append(dict(scene=i,key=k,n=n,initial=x['initial']['completed'],after=m,initial_pct=100*x['initial']['completed']/n,
   post_pct=100*m/n,initial_s=x['init_s'],lns_s=x['lns_s'],replan_s=x['plan_s'],steps=x['steps'],forced=x['forced'],
   bad=x['bad'],trip=len(x['ref']),confirmed=m if ok else 0,unchanged=len(orig&final),raw_J=x['initial']['objective'],post_J=x['after']['objective']))
  for h in K:
   group=[]
   if ok:
    for j in range(16):
     row=rows[k,j,h]
     assert row['scene']==i and row['pax']==m and row['demand']==50-n and row['trip']==len(final)
     assert row['paxok']+row['net']==rows[k,j,'B']['paxok']
     assert 0<=row['both']<=row['cargo']<=row['accepted']<=row['demand']
     assert set(row['pax_details'])==set(rows[k,j,'B']['pax_details'])
     group.append(row)
   coverage.append(dict(scene=i,key=k,policy=h,requested=n,confirmed=m if ok else 0,success=int(ok),
    served_pct=np.mean([r['paxok']*100/n for r in group]) if ok else 0,both=np.mean([r['both'] for r in group]) if ok else 0))
 if i not in common:continue
 joint=set.intersection(*sets)
 for r in z:
  d=r.pop('pax_details')
  r['joint_n']=len(joint);r['common_pct']=100*np.mean([d[str(u)][0] for u in joint])
  r['all_pct']=100*r['paxok']/r['requested']
  r['book_pct']=100*r['paxok']/r['pax']
  r['p95_delay']=np.quantile([max(0,t[1]) for t in d.values()],.95)
  r['pickup_delay']=np.mean([max(0,t[1]) for t in d.values()])
  observations.append(r)
def save(df,n):
 df.to_csv(D/(n+'.csv'),index=False,float_format='%.9g')
p=pd.DataFrame(plans);save(p,'planning')
cov=pd.DataFrame(coverage);save(cov,'all_scenes')
obs=pd.DataFrame(observations);save(obs,'matched_runs')
assert len(obs)==len(common)*4*16*5 and len(p)==256
print('complete scenes, same, plans, runs, runs common',len(common),len(same),int(cov.success.sum()/5),int(cov.success.sum()*16),len(obs))
print(p.groupby('key')[['initial','after','initial_pct','initial_s','lns_s','trip','confirmed','unchanged','forced']].mean().round(4))
print('all',cov[cov.policy=='J2'].groupby('key')[['success','served_pct','both']].mean())
print('common requested pax/cargo and intersection',obs.query('key=="I" and policy=="B" and rep==0')[['requested','demand','joint_n']].sum())
metrics=['both','all_pct','common_pct','book_pct','loss','gain','net','money','money10','extra_km','extra_hours','trip','overtime','shared','accepted','cargo','p95_delay','pickup_delay','ride10','above10','paxok','pax','km','duration','moves','passmoves','tries','caps']
q=obs.groupby(['scene','key','policy'])[metrics].mean().reset_index()
q=pd.concat([q,q[q.key!='I'].groupby(['scene','policy'])[metrics].mean().reset_index().assign(key='DRL')],ignore_index=True)
save(q,'scene_means')
summary=q.groupby(['key','policy'])[metrics].mean().reset_index()
save(summary,'summary')
print(summary[summary.key.isin(['I','DRL'])| (summary.policy=='J2')].iloc[:,:12].round(4).to_string(index=False))
def vec(arm,k,m,ids):
 return q[(q.key==arm)&(q.policy==k)].set_index('scene').loc[ids,m].values
ab=pd.read_csv(D/'ablate.csv',dtype={'key':str})
assert len(ab)==384 and not ab.duplicated(['scene','key','group']).any()
ab['pct']=100*ab.completed/ab.n
ab['stuck']=ab.left>0
print(ab.groupby(['group','key'])[['pct','left','stuck']].mean())
print(ab.groupby('group')[['left','stuck']].sum())
def dmean(f,col):return f[f.key!='I'].groupby('scene')[col].mean()
def imean(f,col):return f[f.key=='I'].set_index('scene')[col].sort_index()
scene=pd.DataFrame({g:dmean(ab[ab.group==g],'pct') for g in ['random','original']})
p['time']=p.initial_s+p.lns_s+p.replan_s
p['c_pct']=100*p.confirmed/p.n
for a,f in [('D',dmean),('I',imean)]:
 for col in ['initial_pct','post_pct','c_pct','time','initial_s','trip','replan_s','lns_s','raw_J','post_J']:
  scene[a+col]=f(p,col)
print(scene.mean(),p.groupby('key').bad.apply(lambda x:sum(x>0)),p.n.sum()/4,p.steps.value_counts())
save(scene.reset_index(),'full64')
out=[]
def bt(z,n,m,primary=False):
 z=np.asarray(z);ix=np.random.default_rng(26121807).integers(0,len(z),(20000,len(z)))
 a=.025/(3 if primary else 1)
 lo,hi=np.quantile(z[ix].mean(1),[a,1-a])
 out.append(dict(name=n,metric=m,sample=len(z),estimate=z.mean(),coverage=1-2*a,lo=lo,hi=hi,positive=sum(z>1e-9),negative=sum(z< -1e-9)))
for z in ['random','original','Iinitial_pct']:
 bt(scene.Dinitial_pct-scene[z],'trained-'+z,'initial_pct',z=='random')
for z in ['post_pct','c_pct','time','trip','initial_s','post_J']:bt(scene['D'+z]-scene['I'+z],'D-I',z)
for h in K:
 co=cov[cov.policy==h]
 for m in ['served_pct','both']:bt(dmean(co,m)-imean(co,m),'all64 D-I '+h,m)
print(cov.query("policy=='J2'").groupby('key').mean(numeric_only=True))
for scope,ids in [('paired',common),('identical',same)]:
 for m in metrics:
  for k in ['DRL','I']:
   for h in ['T10','T20','T30']:
    bt(vec(k,'J2',m,ids)-vec(k,h,m,ids),scope+' '+k+' J2-'+h,m,scope=='paired' and k=='DRL' and h=='T10' and m in ['loss','both'])
  for h in K:bt(vec('DRL',h,m,ids)-vec('I',h,m,ids),scope+' D-I '+h,m)
stats=pd.DataFrame(out);save(stats,'stats')
print(stats[(stats.coverage>.96)|((stats.name.isin(['trained-original','paired D-I J2','paired DRL J2-T10','paired DRL J2-T20','all64 D-I J2']))&stats.metric.isin(['both','loss','money','initial_pct','all_pct','net','common_pct','served_pct','extra_km']))].round(5).to_string(index=False))
mix=[]
for k in ['DRL','I']:
 ids=common
 ix=np.random.default_rng(26121807).integers(0,len(ids),(20000,len(ids)))
 def boot(h,m):
  x=vec(k,h,m,ids);return np.r_[x.mean(),x[ix].mean(1)]
 y=boot('J2','both');ratio=boot('T20','both')/y
 weight=np.full_like(y,np.nan);h0=np.zeros(len(y))
 for l,r in [('T10','T20'),('T20','T30')]:
  x1=boot(l,'both');x2=boot(r,'both')
  ok=(x1-y)*(x2-y)<=0
  ok=ok & np.isnan(weight) & (x1!=x2)
  weight[ok]=(y[ok]-x2[ok])/(x1[ok]-x2[ok]);h0[ok]=int(l[1:])
 for m in ['ratio','weight','loss','both','all_pct','net','extra_km','money','money10']:
  if m in ['ratio','weight']:delta=ratio if m=='ratio' else weight
  else:
   f,g,h=[boot(t,m) for t in ['T10','T20','T30']]
   delta=boot('J2',m)-np.where(h0==10,weight*f+(1-weight)*g,weight*g+(1-weight)*h)
  low,high=np.nanquantile(delta[1:],[.025,.975]);mix.append(dict(key=k,metric=m,estimate=delta[0],low=low,high=high,from_T=h0[0],support=np.isfinite(delta[1:]).mean()))
mix=pd.DataFrame(mix);print(mix);save(mix,'match')
print(summary[summary.key.isin(['I','DRL'])][['key','policy','extra_hours','trip','overtime','shared','accepted','cargo','paxok','pax','km','duration','extra_km','money','money10']].round(4))
