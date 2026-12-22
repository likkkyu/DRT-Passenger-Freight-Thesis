"""Post hoc set-preserving and load-distance diagnostics."""
from policy import *
import pandas as pd
from scipy.spatial.distance import cdist

def metrics(e,clk,r,pure):
 routes=[tuple(v) for v in r['routes']]
 delivered={v for z in routes for v in z if 1<=v<=50 and not e.s['node_type'][v-1]}
 late={v for z in routes for v in clk(z)[1]}
 unit_km=km=both=0.
 for z in routes[:pure]:
  u=0;load=0.;pax=0.
  for v in (*z,0):
   d=e.distance[u][v]
   unit_km+=load*d
   km+=d
   if pax>1e-5:both+=load*d
   if v:
    load+=e.s['demand_cargo'][v-1]
    pax+=e.s['demand_passenger'][v-1]
   u=v
 assert len(delivered)==r['total'] and len(delivered-late)==r['ontime']
 return dict(served=delivered,timely=delivered-late,util=100*unit_km/km,co_util=100*both/km,km=km,shared=r['shared'],added=r['added'],total=r['total'],ontime=r['ontime'])
def summarize(label,df):
 d=df.groupby('scene')[['shared','added','util','co_util','total','ontime']].mean()
 draws=np.random.default_rng(261221954).integers(64,size=(20000,64))
 lo,hi=np.quantile(d.to_numpy()[draws].mean(1),[.025,.975],axis=0)
 print(label,len(df),df.keep.sum(),'kept',int((d.added< -1e-7).sum()),'saving scenes')
 print(pd.DataFrame(dict(mean=d.mean(),lo=lo,hi=hi)).round(5).to_string())
rows=fresh(261221912,64)
changes=[];scores=[]
for seed in [241,523,809]:
 for i,case in enumerate(read(R/f'test_{seed}.json')):
  e=RouteEngine(rows[i],c,p)
  clk=schedule(e)
  n=len(read(R/'test'/f'{i:03d}.json')['original'])
  for mode in ['guarded','strict']:
   m={k:metrics(e,clk,(v if k=='deadline' else v[mode]),n) for k,v in case.items()}
   for k,v in m.items():scores.append(dict(seed=seed,scene=i,mode=mode,method=k,util=v['util'],co_util=v['co_util']))
   a=m['new']
   for k in ['old','deadline','count']:
    b=m[k]
    for rule in ['unrestricted','same','protect']:
     same=a['served']==b['served'] and a['timely']==b['timely']
     ok=b['served']<=a['served'] and b['timely']<=a['timely'] and a['shared']>=b['shared'] and a['added']<=b['added']
     keep=rule=='unrestricted' or (same if rule=='same' else ok)
     changes.append(dict(seed=seed,scene=i,mode=mode,ref=k,rule=rule,keep=keep,**{j:(a[j]-b[j] if keep else 0) for j in ['util','co_util','shared','added','total','ontime']}))
df=pd.DataFrame(changes)
df.to_csv(R/'matched.csv',index=False)
print(pd.DataFrame(scores).groupby(['mode','method'])[['util','co_util']].mean())
for key,z in df.groupby(['mode','ref','rule']):
 if key[2]=='same':
  y=z[z.keep]
  print(key,len(y),'pairs',y.scene.nunique(),'scenes',y[['shared','added']].mean().to_dict())
 else:summarize(key,z)
