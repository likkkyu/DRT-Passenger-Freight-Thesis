from pathlib import Path
import sys,itertools
h=Path(__file__).resolve().parent;prior=h.parent/'model_audit_20261212'
sys.path.insert(0,str(prior))
from audit_dynamic import *
pool=load(src/'dynamic_equal_epoch_budget_20261127/cases.pt')
print('sample',len(pool))
o=pd.read_csv(h/'orders.csv');u=pd.read_csv(h/'runs.csv');tr=pd.read_csv(h/'trips.csv')
assert len(u)==736 and not o.duplicated(['scene','rep','arm','order']).any()
f=o.query('dyn==1 and mode!="pax" and rep==0')
g=f.pivot(index=['scene','order'],columns='arm',values='mode').fillna('-')
print(pd.crosstab(g['D1-SP'],g['D2-SP']))
p=o.query('mode=="pax" and rep>0').copy()
p['d']=p.ride-p.firstride;p['l']=p.pickup-p.firstpick
for arm,x in p.groupby('arm'):
 print(arm,len(x),sum(x.d>5.006),sum(x.l< -5.006),sum(x.d>10.006),x.d.max(),x.l.min(),x.d.clip(lower=0).mean())
rx=[];service=[];diffs=[]
def compare(x,y):
 if isinstance(x,(tuple,list,dict)):
  assert type(x)==type(y) and len(x)==len(y)
  if isinstance(x,dict):assert x.keys()==y.keys()
  for k in x if isinstance(x,dict) else range(len(x)):compare(x[k],y[k])
 elif isinstance(x,float):diffs.append(abs(x-y))
 else:assert x==y
for i,sample in enumerate(pool):
 a=arrays(sample);rel,dead=flow(a,i+27112732);orig=read(exp/f'ch5_20261210/fixed{i}.json');init=orig['initial']
 for arm,level in itertools.product(['insertion','resequence'],[1,2,3]):
  x=read(h/f'raw/{i:02d}-{arm}-{level}.json.gz')
  if level==1:
   old=read(prior/f'extra_events/Trial-{arm}-1-1500-{i}.json.gz')
   compare(x,old)
  assert max(x['trials'])<=1500
  ev=x['events'];prom=x['promises']
  sr={z['node']:z for z in ev if z['event']=='service'}
  acc={z['order']:z for z in ev if z['event']=='accept'}
  row=dict(log=ev,promises=prom,cap=5,minimum=4,budget_seconds=None,completed=len(acc),dynamic_completed=sum(rel[b]>0 for b in acc),active_insertions=sum('plan_pool' in z for z in acc.values()),trips=sum(z['event']=='trip_start' for z in ev),epochs=[])
  auditkey=('D1-SP' if arm=='insertion' else 'D2-SP')+'-5'
  q=audit(a,rel,dead,0,0,0,auditkey,row,init,counted_mode=True)
  assert len(prom)==len(acc) and q['closed']==len(acc)
  early=long=first=firstlong=firstearly=0
  for b in acc:
   if not a[3][b]:continue
   pr=prom[str(b)];base=pr['pickup_start'];before=max(a[2][b+50,0],pr['delivery_arrival'])-base-3
   ride=sr[b+50]['start']-sr[b]['finish'];delay=sr[b]['start']-base;d=ride-before
   assert delay<=5.0060001 and (level<2 or d<=5.0060001) and (level<3 or delay>=-5.0060001)
   late=int(d>5.0060001);adv=int(delay< -5.0060001)
   early+=adv;long+=late
   initial=b in init[pr['vehicle']]
   if initial:first+=1;firstlong+=late;firstearly+=adv
   service.append([i,arm,level,b,initial,base,before,delay,d])
  rx.append(dict(scene=i,arm=arm,level=level,pax=q['pax'],early=early,long=long,first=first,firstlong=firstlong,firstearly=firstearly,dyn=q['dyn'],dynP=q['dyn']-q['dynF'],dynF=q['dynF'],dynOK=q['dynOK'],allOK=q['allOK'],trips=q['trip'],km=q['km'],trials=sum(x['trials']),caps=x['trials'].count(1500)))
print('largest numerical difference vs archived replay',max(diffs));assert max(diffs)<1e-7
d=pd.DataFrame(rx);d.to_csv(h/'guard_runs.csv',index=False)
z=pd.DataFrame(service,columns='scene arm level order opening pickup ride shift extra'.split());z.to_csv(h/'passengers.csv',index=False)
t=z[z.opening].groupby(['scene','order']);assert len(t)==298 and t.size().eq(6).all()
assert (t.pickup.max()-t.pickup.min()).max()<1e-7 and (t.ride.max()-t.ride.min()).max()<1e-7
print(d.groupby(['arm','level']).sum().round(3).to_string())
print(z.groupby(['arm','level'])[['extra','shift']].agg(['min','mean','max']).round(3))
rng=np.random.default_rng(26121305);ids=rng.integers(0,32,(20000,32));res=[]
def delta(a,b,name,cols):
 assert np.array_equal(a.scene.values,b.scene.values)
 for col in cols:
  x=a[col].values-b[col].values
  lo,hi=np.percentile(x[ids].mean(axis=1),[2.5,97.5])
  res.append([name,col,x.sum(),x.mean(),lo,hi,(x>1e-7).sum(),(abs(x)<=1e-7).sum(),(x< -1e-7).sum()])
q=u[u.rep==0].sort_values('scene')
for arm,previous in [('D1-SP','D0'),('D2-SP','D1-SP')]:
 delta(q[q.arm==arm],q[q.arm==previous],arm,'joint separate freight km mixed empty mins n via timely'.split())
cells={(k,l):d[(d.arm==k)&(d.level==l)] for k in ['insertion','resequence'] for l in range(1,4)}
cols='dyn dynP dynF dynOK allOK trips km'.split()
for k in ['insertion','resequence']:
 for j in [2,3]:
  delta(cells[k,j],cells[k,1],k+str(j)+'-1',cols)
for j in [1,2,3]:
 delta(cells['resequence',j],cells['insertion',j],'D2-D1-'+str(j),cols)
rep=u[u.rep>0].groupby(['arm','scene'],as_index=False).mean(numeric_only=True)
for suffix in ['','-5']:
 delta(rep[rep.arm=='D2-SP'+suffix],rep[rep.arm=='D1-SP'+suffix],'repeated'+suffix,'joint separate freight km mixed timely'.split())
r=pd.DataFrame(res,columns='contrast metric total mean lo hi positive tied negative'.split());r.to_csv(h/'ci.csv',index=False)
print(r.round(4).to_string(index=False))
for j in [2,3]:
 def gain(i):
  a=cells['resequence',i].reset_index(drop=True);b=cells['insertion',i].reset_index(drop=True)
  return a.assign(**{c:a[c]-b[c] for c in cols})
 delta(gain(j),gain(1),'interaction-'+str(j),cols)
wide=z[z.opening].pivot(index=['scene','order'],columns=['arm','level'],values='extra')
for arm in ['insertion','resequence']:
 vals=wide[arm];print('opening',arm,vals.max().to_dict())
print('direct comparison',res[-7])
print(z.query('(scene==11 and order==21) or (scene==7 and order==46)').to_string(index=False))
pd.DataFrame(res,columns=r.columns).to_csv(h/'ci.csv',index=False)
for i in range(32):
 for arm in ['insertion','resequence']:
  x=read(h/f'raw/{i:02d}-{arm}-2.json.gz');y=read(h/f'raw/{i:02d}-{arm}-3.json.gz')
  if x!=y:print('changed',i,arm)
