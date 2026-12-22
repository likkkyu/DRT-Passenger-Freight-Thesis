import gzip,json,numpy as np,pandas as pd,sys
from pathlib import Path
fixed=json.load(open('fixed.json'))
modes=['check','dev','v0','v1','v3','v4','half','p3','p8','p10','wide','stream']
allrows=[]
for mode in sys.argv[1:] or modes:
 group='check' if mode=='check' else 'dev'
 ids={x['scene'] for x in fixed if x['group']==group and not x['bad']}
 files=sorted(Path(mode).glob('*.json.gz'))
 assert {int(f.name[:3]) for f in files}==ids
 for f in files:
  for t in json.load(gzip.open(f)):
   for r,z,c,h in t:
    assert r['scene']==int(f.name[:3]) and r['mode']==mode and len(z)==r['loss'] and r['accepted']==len(c)
    r['cases']=int(r['loss']>0);r['charged']=int(r['cargo']>0)
    r['late10']=sum(a[1]>10.006 for a in z.values())
    r['money']=8*r['cargo']-r['dkm']-13.4*r['do']
    r['money10']=r['money']-10*r['dh'];r['net']=r['loss']-r['gain']
    r['cap']=int(r['caps']>0)
    allrows.append(r)
df=pd.DataFrame(allrows)
assert not df.duplicated(['mode','scene','rep','policy']).any()
d=df.set_index(['mode','policy','scene','rep']).sort_index()
metrics=['both','loss','cargo','net','gain','overtime','late_return','paxok','trip','pax','cases','dkm','dh','money','money10','cap','delays','late10']
summary=d.groupby(level=[0,1])[metrics].mean()
summary['pass']=100*summary.paxok/summary.pax
summary['over']=100*summary.overtime/summary.trip
summary['risk']=summary.loss/summary.both
for m in df['mode'].unique():
 u=d.loc[m];n=30 if m in ['dev','check'] else 10
 for k in u.index.levels[0].intersection(u.index.get_level_values(0)):
  w=u.loc[k];assert w.index.equals(u.loc['P'].index)
  assert len(w)==n*(94 if m=='check' else 32)
  assert (w.net==u.loc['P'].paxok-w.paxok).all()
  for name,sub in [('all',w),('safe',w[w.safe>0]),('active',w[(w.safe>0)&(w.charged>0)])]:
   for stat,val in [('n',len(sub)),('events',sub.cases.sum()),('lost',sub.loss.sum()),('scenes',sub[sub.loss>0].index.get_level_values(0).nunique())]:
    summary.loc[(m,k),name+stat]=val
summary.to_csv('summary.csv')
df.to_csv('runs.csv.gz',index=False)
if 'dev' in df['mode'].unique():
 old=pd.read_csv('../promise_floor_20261213/runs.csv.gz')
 for k,arm,r in [('P','B1',0),('I','B2',0),('R','B3',0),('I20','B2',20),('T10','B3',10),('T20','B3',20)]:
  z=old[(old.lead==0)&(old.arm==arm)&(old.reserve==r)].set_index(['scene','rep']).sort_index()
  w=d.loc['dev',k]
  assert w.index.equals(z.index)
  for c in ['paxok','both','overtime','cargo','km','duration','caps','tries','accepted','late_return','moves','passmoves','own5','ride']:
   assert np.allclose(w[c],z[c],rtol=0,atol=1e-8),(c,k)
  assert (w.loss==z.ref_lose).all() and (w.gain==z.ref_recover).all()
 print('5760 historical comparisons verified')
print(summary.loc['check'][['both','loss','pass','over','money','money10','safen','activen','activeevents','activelost','activescenes','cap']].round(4).to_string())
def stats(t):
 ans={}
 for k,a in zip(keys,t.swapaxes(0,1)):
  for j,z in enumerate(cols):ans[k+z]=a[:,j]
  with np.errstate(divide='ignore',invalid='ignore'):
   ans[k+'ratio']=a[:,1]/a[:,0]
   ans[k+'rate']=a[:,5]/a[:,6]*100
 for l,h in [('G','R'),('J','T10'),('R','I'),('T20','R'),('J','R'),('J','T20'),('G','T10')]:
  for z in cols+['ratio','rate']:ans[l+'-'+h+z]=ans[l+z]-ans[h+z]
  ans[l+'-'+h+'equal']=ans[l+'loss']-ans[h+'loss']*ans[l+'both']/ans[h+'both']
 return pd.DataFrame(ans)
keys=['P','I','R','T10','T20','G','J'];cols=['both','loss','net','money','money10','overtime','trip','cargo','dh','dkm']
for mode in ['check','dev']:
 if mode not in df['mode'].unique():continue
 mm=94 if mode=='check' else 32
 x=np.stack([d.loc[mode,k][cols].to_numpy().reshape(mm,30,-1) for k in keys],axis=2)
 rng=np.random.default_rng(261212)
 I=rng.integers(mm,size=(10000,mm,1))
 boot=[]
 for i in range(0,10000,50):
  j=rng.integers(30,size=(50,mm,30))
  boot.append(x[I[i:i+50],j].mean((1,2)))
 q=stats(np.vstack(boot)).quantile([.025,.975]).T
 q['mean']=stats(x.mean((0,1))[None]).iloc[0]
 q.to_csv(mode+'_ci.csv')
 print(mode,q.loc[[a+b for a in ('G-R','J-T10','J-T20') for b in ('loss','both','equal','net')]].round(5))
