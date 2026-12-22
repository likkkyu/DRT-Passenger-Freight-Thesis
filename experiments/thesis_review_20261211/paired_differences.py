import json,numpy as np,glob,csv
from pathlib import Path
E=Path('experiments')
load=lambda f:json.load(open(f))
for j in range(2):
 gain=np.zeros(2);loss=gain.copy();dd=[]
 for i in range(32):
  a=load(E/'ch5_20261210'/f'fixed{i}.json');s=[]
  for arm in ['D0','D1-SP','D2-SP'][j:j+2]:
   r=a['results'][arm];ids={e['node']-50 for e in r['log'] if e['event']=='service' and e['node']>50 and a['rel'][str(e['node']-50)]>0}
   s.append([set(x for x in ids if a['types'][x-1]==t) for t in (1,0)])
  gain+=[len(y-x) for x,y in zip(*s)];loss+=[len(x-y) for x,y in zip(*s)];dd.append([len(y)-len(x) for x,y in zip(*s)])
 print('gain loss',gain,loss,'ci',np.percentile(np.array(dd)[np.random.default_rng(261210).integers(32,size=(20000,32))].mean(1),[2.5,97.5],axis=0))
f=load(E/'ch4_factorial_20261211/runs.json')
for i in range(4):
 a=f[i::4];print('arm',i,np.array([x['old']+x['new'] for x in a]).sum(0),sum(d[0]>5 for x in a for d in x['delta']))
a=np.loadtxt(E/'ch6_20261211/margins.csv',skiprows=1,delimiter=',');b=np.loadtxt(E/'ch7_20261211/alpha.csv',skiprows=1,delimiter=',');x=a[a[:,2]==5];y=b[b[:,1]==.05];assert np.array_equal(x[:,:2],y[:,[0,2]])
rng=np.random.default_rng(261211);i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
for z,d in [(x[:,5]-y[:,4],np.ones(960)),(x[:,9]-y[:,8],x[:,4]),(x[:,8]-y[:,7],x[:,3])]:
 p=z.reshape(32,30)[i,j].sum((1,2))/d.reshape(32,30)[i,j].sum((1,2));print('diff',z.sum()/d.sum(),np.percentile(p,[2.5,97.5]))
for i in [0,5,10]:
 r=a[a[:,2]==i];print(i,r[:,5:].sum(0))
