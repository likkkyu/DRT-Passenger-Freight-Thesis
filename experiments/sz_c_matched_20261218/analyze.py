"""Paired across independent demand scenes, never treating replicas as independent."""
import csv,gzip,json,itertools,sys
from pathlib import Path
import numpy as np,pandas as pd
root=Path(__file__).resolve().parent
test='smoke' in sys.argv
D=['1234','4321','8765'];R=['R'+k for k in D];arms=D+['I']+R
idx=list(range(352,356 if test else 448))
groups={'D':D,'R':R,'I':['I'],**{k:[k] for k in D+R}}
policies=['B','J2','T10']
def save(d,name):
 if not test:d.to_csv(root/(name+'.csv'),index=False,float_format='%.9g')
def edges(routes):
 return set((p,q) for r in routes for p,q in zip(r,r[1:]))
plans=[];records=[]
for i in idx:
 jobs=json.loads((root/f'plans/{i}.json').read_text())
 assert set(jobs)==set(arms)
 total_passengers=jobs['I']['passengers']
 k=jobs['I']['K']
 pass_set=set(range(1,51))-set(jobs['I']['cargo'])
 assert len(pass_set)==total_passengers
 data=json.load(gzip.open(root/f'results/{i}.gz'))
 pay={}; seen=set()
 for r in data:
  key=r['key']; a=(key,r['rep'],r['policy'])
  assert a not in seen and r['scene']==i and not jobs[key]['bad']
  assert r['trip']==k and r['pax']==total_passengers
  assert 0<=r['both']<=r['cargo']<=r['accepted']<=r['demand']==50-total_passengers
  seen.add(a)
  people=r.pop('pax_details')
  p={int(u):t[3] for u,t in people.items()}
  assert set(p)==pass_set and pay.setdefault(key,p)==p
  r['passrate']=100*r['paxok']/total_passengers
  r['time_shift']=np.mean([t[1] for t in people.values()])
  r['pickup_ride_rate']=100*(1-r['either']/total_passengers)
  r['return_ot']=100*r['overtime']/k
  r['loss100']=r['loss']*100
  r['shared_rate']=100*r['shared']/r['demand']
  r['freightrate']=100*r['both']/r['demand']
  records.append(r)
 assert seen==set(itertools.product(pay,range(16),policies))
 for key,p in jobs.items():
  assert set(range(1,51))-set(p['cargo'])==pass_set
  assert p['K']==k==len(p['buffer']) and all(len(r)>=8 for r in p['buffer'])
  assert set(u for r in p['buffer'] for u in r if u<=50)==pass_set
  assert p['bad']>=0 and (key in pay)==(p['bad']==0)
  raw=edges(p['raw']); ref=edges(p['ref']); end=edges(p['buffer'])
  shift=[abs(pay[key][u]-pay['I'][u]) for u in pass_set] if key in pay and 'I' in pay else []
  plans.append(dict(scene=i,key=key,group='D' if key in D else ('R' if key in R else 'I'),n=total_passengers,K=k,ok=int(not p['bad']),
      violation=p['bad'],initial=100*p['initial']['completed']/total_passengers,placed=p['placed'],rawK=len(p['raw']),
      retained=100*len(raw&end)/len(raw) if raw else None,raw_arcs=len(raw),same_arcs=len(raw&end),
      from_projected=100*len(ref&end)/len(ref),shift_I=np.mean(shift) if shift else None,identical_I=int(max(shift)<1.e-6) if shift else None))
p=pd.DataFrame(plans);save(p,'plan_audit')
print('plans\n',p.groupby('group').agg(dict(ok='sum',initial='mean',placed='mean',retained='mean',from_projected='mean',shift_I='mean',identical_I='sum',n='mean',K='mean')))
raw=pd.DataFrame(records)
metrics=['both','passrate','loss100','accepted','cargo','shared','trip','km','extra_km','money','money10','freightrate','time_shift','overtime','late_return','caps','extra_hours','pickup_ride_rate','return_ot','own5']
m=raw.groupby(['scene','key','policy'])[metrics].mean()
save(m.reset_index(),'scenes')
ok=p.pivot(index='scene',columns='key',values='ok')
scopes={'common7':ok.index[ok[arms].all(axis=1)],'common4':ok.index[ok[D+['I']].all(axis=1)],'failure_zero':ok.index}
summary=[];tab=[]
for scope,ids in scopes.items():
 ids=ids.to_list();n=len(ids)
 print(scope,n)
 if not n:continue
 mets=metrics if scope!='failure_zero' else ['both','passrate','accepted','cargo','shared','freightrate']
 wgt=np.random.default_rng(26121823).integers(n,size=(20000,n))
 ww=np.array([np.bincount(w,minlength=n) for w in wgt])
 def contrast(name,L,H,comp):
  if n==0:return
  diff=L-H
  lo,hi=np.percentile(ww@diff/n,[2.5,97.5],axis=0) if n>1 else (np.full(len(mets),np.nan),)*2
  for j,metric in enumerate(mets):
   v=diff[:,j]
   tab.append(dict(scope=scope,n=n,policy=name,contrast=comp,metric=metric,left=L[:,j].mean(),right=H[:,j].mean(),diff=v.mean(),lo=lo[j],hi=hi[j],positive=(v>1e-9).sum(),neutral=(abs(v)<=1e-9).sum(),negative=(v< -1e-9).sum(),sd=v.std(ddof=1)))
 means={}
 select=[k for k in groups if scope!='common4' or k not in R+['R']]
 for pol in policies:
  for k in select:
   ix=pd.MultiIndex.from_product([ids,groups[k],[pol]],names=m.index.names)
   val=m.reindex(ix)[mets]
   if scope=='failure_zero': val=val.fillna(0)
   assert not val.isna().any().any()
   M=means[k,pol]=val.to_numpy().reshape(n,-1,len(mets)).mean(axis=1)
   summary.append(dict(scope=scope,policy=pol,group=k,n=n,**dict(zip(mets,M.mean(axis=0)))))
  for g,h in [('D','I'),('D','R')]+[(k,'I') for k in D]+[(k,'R'+k) for k in D]:
   if h in select:contrast(pol,means[g,pol],means[h,pol],g+'-'+h)
 if scope!='failure_zero':
  for g in ['D','I']+(['R'] if 'R' in select else []):
   contrast('J2-T10',means[g,'J2'],means[g,'T10'],g)
  contrast('interaction',means['D','J2']-means['D','T10'],means['I','J2']-means['I','T10'],'D-I')
tab=pd.DataFrame(tab);save(tab,'contrasts');save(pd.DataFrame(summary),'summary')
print('trajectory count',len(raw),'event count',raw.events.sum())
print(tab.query("scope=='common7' and policy=='J2' and contrast in ['D-I','D-R'] and metric in ['both','passrate','loss100','money10']").round(5).to_string(index=False))
