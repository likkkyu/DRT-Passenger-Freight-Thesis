from pathlib import Path
import numpy as np,pandas as pd,json
g=Path(__file__).resolve().parent
import sys
flex='flex' in sys.argv
prefix='flex_' if flex else ''
t=pd.read_csv(g/('flexible.csv.gz' if flex else 'runs.csv.gz'));assert len(t)==5760
t['group']=t.supply.str[0]+t.arm.str[-1]
t['cost']=t.km+13.4*t.overtime
t['pay']=t.cost-8*t.cargo
t['bothpay']=t.cost-8*t.both
t['lost']=t.base_n-t.paxok
t['delay5']=t.own5
metrics='base_n trip pax unserved paxok lost delay5 km duration overtime cargo both cost pay bothpay'.split()
rng=np.random.default_rng(261212)
i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
W=np.ones((10001,960))
for u,ids in enumerate((30*i+j).reshape(10000,960),1):W[u]=np.bincount(ids,minlength=960)
del i,j
out={};raw={};ci=[];sc=[]
def add(key,x):
 y=pd.DataFrame(x,columns=metrics)
 y['coverage']=100*y.paxok/y.base_n
 y['conditional']=100*y.paxok/y.pax
 y['over']=100*y.overtime/y.trip
 return y
def report(key,y):
 lo,hi=np.percentile(y.to_numpy()[1:],[2.5,97.5],axis=0)
 for k,v,l,h in zip(y.columns,y.iloc[0],lo,hi):ci.append([key,k,v,l,h])
for name,a in t.groupby('group'):
 a=a.sort_values(['scene','rep'])
 assert a[['scene','rep']].values.tolist()==[[i,j] for i in sorted(t.scene.unique()) for j in range(30)]
 assert a.base_n.sum()==958*30 and a.pax.sum()==(958 if name[0]=='f' else (824 if flex else 815))*30
 assert a.demand.sum()==629*30 and a.trip.sum()==(171 if name[0]=='f' else 139)*30
 assert a.accepted.ge(a.cargo).all() and a.cargo.ge(a.both).all()
 raw[name]=a.groupby('scene')[metrics].mean()
 out[name]=add(name,W@a[metrics].to_numpy()/960)
 report(name,out[name])
for a,b in [('f1','l1'),('f2','l2'),('f3','l3'),('f2','l1'),('f3','l1'),('f2','f1'),('f3','f1'),('l2','l1'),('l3','l1')]:
 key=a+'-'+b
 y=out[a]-out[b]
 if b[0]=='l' and a[0]=='f':
  assert (y.paxok>0).all()
  y['per_served']=y.pay/y.pax
  y['per_compliant']=y.pay/y.paxok
 report(key,y)
 d=raw[a]-raw[b];d['comparison']=key
 sc.append(d.reset_index())
 print(key,'scene pay+/0/-',sum(d.pay>1e-7),sum(abs(d.pay)<=1e-7),sum(d.pay< -1e-7),'ok+/0/-',sum(d.paxok>0),sum(d.paxok==0),sum(d.paxok<0))
for arm in '23':
 report('interaction'+arm,(out['f'+arm]-out['l'+arm])-(out['f1']-out['l1']))
df=pd.DataFrame(ci,columns='comparison metric mean low high'.split())
df.to_csv(g/(prefix+'intervals.csv'),index=False);pd.concat(sc).to_csv(g/(prefix+'cases.csv'),index=False)
print(df.pivot(index='comparison',columns='metric',values='mean')[['pax','paxok','coverage','conditional','km','overtime','cargo','both','pay','bothpay','per_compliant']].round(3).to_string())
