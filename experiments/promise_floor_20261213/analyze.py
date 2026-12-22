from pathlib import Path
import numpy as np,pandas as pd,json,gzip
n=Path(__file__).resolve().parent
rows=[]; files=sorted((n/'raw').glob('*.json.gz'))
assert len(files)==960
for file in files:
 with gzip.open(file) as f:g=json.load(f)
 assert len(g)==30
 pax={(r['arm'],r['reserve'],r['lead']):{x[0]:x[1:] for x in p} for r,p,_,_ in g}
 for r,p,c,counts in g:
  a,t,b=r['arm'],r['reserve'],r['lead']
  o=pax[(a,t,-1)]
  ref=pax[(a[0]+'1',0,b)]
  cur=pax[(a,t,b)]
  assert ref.keys()==cur.keys()==o.keys() and len(cur)==r['pax']
  for d in [ref,o]:assert all(abs(d[k][0]-v[0])<1e-7 for k,v in cur.items())
  assert max(counts)<=1500 and sum(counts)==r['tries'] and len(c)==r['accepted']
  for key,d in [('lead',o),('ref',ref)]:
   r[key+'_lose']=sum(d[k][4]>v[4] for k,v in cur.items())
   r[key+'_recover']=sum(d[k][4]<v[4] for k,v in cur.items())
   r[key+'_newride']=sum(d[k][5]<v[5] for k,v in cur.items())
   r[key+'_ride5']=sum(v[2]-d[k][2]>5.006 for k,v in cur.items())
   r[key+'_ride10']=sum(v[2]-d[k][2]>10.006 for k,v in cur.items())
   r[key+'_maxride']=max(v[2]-d[k][2] for k,v in cur.items())
  assert all(v[1]>=v[0]-b-1e-6 for v in cur.values()) if b>=0 else r['held']==0
  rows.append(r)
df=pd.DataFrame(rows)
ix=['scene','rep','arm','reserve'];assert not df.duplicated(ix+['lead']).any()
base=df.query('lead==-1').set_index(ix)
v=pd.read_csv(n.parent/'ch6_budget_20261213/runs.csv.gz').query('limit==1500').set_index(ix)
assert len(v)==7680 and (base.loc[v.index].run_hash==v.run_hash).all()
e=pd.read_csv(n.parent/'dynamic_calibrated_20261212/runs.csv').query('cv==0.2 and (reserve==0 or arm.str.startswith("B"))',engine='python').set_index(ix)
assert len(e)==7680 and np.allclose(e,base.loc[e.index,e.columns],atol=1e-8,rtol=0)
print('Matched previous summary rows',len(e),'including 1920 passenger-only. Matched hashes for all',len(v),'cargo runs.')
df['base']=df.arm.str[0]
q=df.query('arm=="A1" or arm=="B1"').set_index(['scene','rep','base','lead'])
df=df.join(q[['km','duration','overtime','paxok']],on=q.index.names,rsuffix='_0',validate='many_to_one')
for k in ['km','duration','overtime']:df['d'+k]=df[k]-df[k+'_0']
assert (df.paxok-df.paxok_0==df.ref_recover-df.ref_lose).all()
df['full']=8*df.cargo-df.dkm-13.4*df.dovertime
df['timely']=8*df.both-df.dkm-13.4*df.dovertime
df['full10']=df.full-df.dduration/6;df['paid10']=df.timely-df.dduration/6
df.to_csv(n/'runs.csv.gz',index=False)
rng=np.random.default_rng(261212)
sc=rng.integers(32,size=(10000,32,1))
rep=rng.integers(30,size=(10000,32,30))
W=np.ones((10001,960))
for j,a in enumerate((30*sc+rep).reshape(-1,960),1):W[j]=np.bincount(a,minlength=960)
metrics='cargo both overtime hold held full timely dkm dduration full10 paid10 lead_lose lead_recover ref_lose ref_recover'.split()
rates={'tripPct':'overtime','over5Pct':'own5','earlyPct':'early','ridePct':'ride','okPct':'paxok','over10Pct':'above10','heldPct':'held','newridePct':'lead_newride','ride5Pct':'lead_ride5'}
names=metrics+list(rates)+['avgRide','meanLate','rateGap']
res={};ci=[];levels=[]
def add(name,z):
 for k,x,l,h in zip(names,z[0],*np.percentile(z[1:],[2.5,97.5],axis=0)):
  ci.append([name,k,x,l,h])
for (a,r,b),g in df.groupby(['arm','reserve','lead']):
 g=g.sort_values(['scene','rep'])
 assert g[['scene','rep']].values.tolist()==[[i,j] for i in sorted(df.scene.unique()) for j in range(30)]
 assert (g.pax.sum(),g.trip.sum(),g.demand.sum())==(28740,5130,18870)
 h=g.select_dtypes('number');m=pd.DataFrame(redacted@example.org,columns=h.columns)
 z=m[metrics].copy()/960
 for k,v in rates.items():z[k]=100*m[v]/(m.trip if k=='tripPct' else m.pax)
 z['avgRide']=m.ride_minutes/m.pax;z['meanLate']=m.late_minutes/m.pax
 z['rateGap']=100*(m.paxok-m.paxok_0)/m.pax
 key=a+'r'+str(r)+'b'+str(b)
 res[key]=z.values;add(key,z.values)
 rec={'group':key,**z.iloc[0].to_dict()}
 for k in 'cargo both overtime paxok held lead_lose lead_recover lead_newride lead_ride5 lead_ride10 ref_lose ref_recover'.split():rec[k+'_total']=int(g[k].sum())
 rec['biggestRide']=g.lead_maxride.max()
 levels.append(rec)
for a in sorted(set(s.split('b')[0] for s in res)):
 for b in [0,5]:
  k=a+'b'+str(b);add(k+'-original',res[k]-res[a+'b-1'])
for b in [-1,0,5]:
 for a,c in [('B1r0','A1r0'),('B3r0','B2r0'),('B3r20','B3r0'),('B2r10','B2r0'),('B3r20','B1r0'),('B2r10','B1r0')]:
  add(a+'-'+c+'b'+str(b),res[a+'b'+str(b)]-res[c+'b'+str(b)])
x=pd.DataFrame(levels);x.to_csv(n/'levels.csv',index=False)
y=pd.DataFrame(ci,columns=['contrast','metric','value','low','high']);y.to_csv(n/'intervals.csv',index=False)
print(x[['group','heldPct','hold','tripPct','okPct','ridePct','over5Pct','both','full','timely','rateGap']].round(4).to_string(index=False))
print(y.query("contrast in ['B1r0b0-original','B2r10b0-original','B3r20b0-original','B1r0-A1r0b0','B3r20b0','B2r10b0'] and metric in ['okPct','tripPct','both','full','timely','rateGap']").round(5).to_string(index=False))
