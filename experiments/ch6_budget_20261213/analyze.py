"""Per-scene and replication paired analysis. Run after experiment.py."""
from pathlib import Path
import numpy as np,pandas as pd, gzip,json
g=Path(__file__).resolve().parent
e=g.parent/'dynamic_calibrated_20261212';h=g.parent/'degree_review_20261212'
t=pd.read_csv(e/'runs.csv').query('cv==0.2')
t=pd.concat([t]+[pd.read_csv(f) for f in sorted((h/'rows').glob('*_20.csv'))])
u=['scene','rep','arm','reserve']
assert len(t)==13440 and not t.duplicated(u).any()
arr=[]
for f in sorted((g/'raw').glob('*.json.gz')):
 data=json.load(gzip.open(f))
 assert len(data)==32
 for d,counts,choices in data:
  assert f.name==f"{d['scene']:03}_{d['rep']:02}.json.gz"
  assert d['peak']==max(counts)<=d['limit'] and d['caps']==counts.count(d['limit'])
  assert len(choices)==d['accepted']==len(set(v[1] for v in choices))
  assert (d['limit']<250000 or d['caps']==0)
  d.update(budget=min(250000,d['limit']),active=sum(c>0 for c in counts))
  arr.append(d)
r=pd.DataFrame(arr);assert len(r)==30720 and not r.duplicated(u+['budget']).any()
r=r.sort_values(u+['budget'])
t=t.set_index(u).sort_index()
mid=r[r.budget==1500].set_index(u).sort_index();z=t.loc[mid.index]
assert len(z)==7680 and z.index.equals(mid.index)
for c in z:assert np.allclose(z[c],mid[c],rtol=0,atol=1e-8),c
print('middle vs archived summaries:',len(z),'all',len(z.columns),'outcomes match')
print('high limit actual',r['limit'].max(),'peak',r.peak.max(),'new logs',r.events.sum(),'candidates',r.tries.sum())
rng=np.random.default_rng(261212)
i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
W=np.vstack([np.bincount(v,minlength=960) for v in (i*30+j).reshape(-1,960)])
W=np.vstack([np.ones(960),W])/960
del i,j
k=['scene','rep']
base={a:t.reset_index().query('arm==@a').set_index(k).sort_index() for a in ['A1','B1']}
assert base['A1'].index.equals(base['B1'].index)
runs=[];est={};levels=[];ints=[];order={}
def collect(key,x):
 cols='cargo both paxok own5 overtime trip pax km duration caps tries moves passmoves full timely dkm deltaov share_active'.split()
 y=pd.DataFrame(W@x[cols].values,columns=cols)
 y['over']=100*y.overtime/y.trip;y['ok']=100*y.paxok/y.pax;y['late']=100*y.own5/y.pax
 est[key]=y
def interval(what,plan,buf,B,q):
 for c in ['cargo','both','over','ok','late','full','timely','dkm','deltaov','caps','tries','passmoves']:
  v=q[c].values
  lo,hi=np.percentile(v[1:],[2.5,97.5])
  ints.append([what,plan,buf,B,c,v[0],lo,hi])
for a,w in base.items():
 w=w.copy()
 for col in 'full timely dkm deltaov share_active'.split():w[col]=0
 collect((a,0,0),w)
for key,s in r.groupby(['arm','reserve','budget']):
 a,buf,B=key
 s=s.set_index(k).sort_index()
 w=base[a[0]+'1']
 assert s.index.equals(w.index) and len(s)==960 and (s.pax==w.pax).all() and (s.trip==w.trip).all()
 assert s.pax.sum()==28740 and s.trip.sum()==5130 and s.demand.sum()==18870
 s['dkm']=s.km-w.km;s['deltaov']=s.overtime-w.overtime
 s['full']=8*s.cargo-s.dkm-13.4*s.deltaov;s['timely']=s.full-8*(s.cargo-s.both)
 s['share_active']=s.caps/s.active.replace(0,np.nan)*100;s['share_active']=s.share_active.fillna(0.)
 runs.append(s.reset_index())
 collect(key,s)
 y=est[key]
 levels.append(dict(arm=a,reserve=buf,budget=B,peak=s.peak.max(),**y.iloc[0].to_dict()))
 interval('level',a,buf,B,y)
 interval('vs_passenger',a,buf,B,y-est[a[0]+'1',0,0])
 order[key]=s
pd.concat(runs).to_csv(g/'runs.csv.gz',index=False,compression={'method':'gzip','mtime':1})
pd.DataFrame(levels).to_csv(g/'levels.csv',index=False)
L=pd.DataFrame(levels)
print(L[['arm','reserve','budget','peak','caps','tries','cargo','both','over','ok','full','timely']].round(4).to_string(index=False))
changes=[]
for plan,buf in [('A',0),('B',0),('B',10),('B',20)]:
 a,b=plan+'2',plan+'3'
 for B in (500,1500,6000,250000):
  D=est[b,buf,B]-est[a,buf,B]
  interval('D3-D2',plan,buf,B,D)
  delta=D-(est[b,buf,1500]-est[a,buf,1500])
  interval('interaction',plan,buf,B,delta)
  for arm in [a,b]:
   u=order[arm,buf,B];v=order[arm,buf,1500]
   z=(u.both-v.both).groupby('scene').sum()
   changes.append([arm,buf,B,int((z<0).sum()),int((z==0).sum()),int((z>0).sum()),int((u.both!=v.both).sum()),int((u.cargo!=v.cargo).sum())])
   interval('vs1500',arm,buf,B,est[arm,buf,B]-est[arm,buf,1500])
   if buf:interval('vs0min',arm,buf,B,est[arm,buf,B]-est[arm,0,B])
pd.DataFrame(changes,columns='arm reserve budget down same up diff_both diff_cargo'.split()).to_csv(g/'scene_changes.csv',index=False)
c=pd.DataFrame(ints,columns='contrast plan reserve budget metric estimate lower upper'.split());c.to_csv(g/'intervals.csv',index=False)
print(c.query("contrast in ['D3-D2','interaction'] and reserve==0 and metric in ['both','cargo'] and plan=='B'").round(5).to_string(index=False))
print(c.query("contrast in ['vs_passenger','vs1500'] and plan=='B3' and budget==250000 and metric in ['both','full','timely','ok','over']").round(5).to_string(index=False))
