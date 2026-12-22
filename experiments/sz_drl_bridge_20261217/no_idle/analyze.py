"""Prespecified scene contrasts and transparent sensitivity subsets."""
from pathlib import Path
import gzip,json
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
A=['I','1234','4321','8765'];K=['B','T10','J2']
plans=[];observations=[];common=[];same=[];coverage=[]
for i in range(224,288):
 ps=json.loads((D/f'plans/{i}.json').read_text())
 assert set(ps)==set(A)
 sets=[{u for r in x['buffer'] for u in r if u<=50} for x in ps.values() if not x['bad']]
 if len(sets)==4:
  common.append(i)
  if all(z==sets[0] for z in sets):same.append(i)
 z=json.load(gzip.open(D/f'results/{i}.gz'))
 assert len(z)==len(sets)*48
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
assert len(obs)==len(common)*4*16*3 and len(p)==256
print('complete scenes, same, plans, runs, runs common',len(common),len(same),int(cov.success.sum()/3),int(cov.success.sum()*16),len(obs))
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
stats=[]
for name,ids in [('paired',common),('same_bookings',same),('all64',list(range(224,288)))]:
 ix=np.random.default_rng(26121703).integers(0,len(ids),(20000,len(ids)))
 def boot(d,label,m,primary=False):
  a=.0125 if primary else .025
  lo,hi=np.quantile(d[ix].mean(1),[a,1-a])
  stats.append(dict(scope=name,n=len(ids),comparison=label,metric=m,estimate=d.mean(),coverage=1-2*a,low=lo,high=hi,positive=(d>1e-8).sum(),negative=(d< -1.e-8).sum()))
 if name=='all64':
  for m in ['served_pct','both']:
   a=cov[cov.policy=='J2'].pivot(index='scene',columns='key',values=m)
   boot((a[A[1:]].mean(axis=1)-a.I).values,'DRL-I J2',m)
  continue
 for m in metrics:
  for h in K:
   boot(vec('DRL',h,m,ids)-vec('I',h,m,ids),'DRL-I '+h,m,name=='paired' and h=='J2' and m in ['both','all_pct'])
  impacts=[]
  for k in ['DRL','I']:
   effect=vec(k,'J2',m,ids)-vec(k,'T10',m,ids);impacts.append(effect)
   boot(effect,k+' J2-T10',m)
  boot(impacts[0]-impacts[1],'interaction',m)
stats=pd.DataFrame(stats);save(stats,'contrasts')
print(stats[(stats.metric.isin(['both','all_pct','loss','money','common_pct','served_pct']))&(stats.comparison.isin(['DRL-I J2','DRL J2-T10','interaction']))&(stats.scope!='same_bookings')].round(4).to_string(index=False))
