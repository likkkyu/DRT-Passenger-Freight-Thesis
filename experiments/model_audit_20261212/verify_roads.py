from audit_dynamic import *
# Rebuild stop clocks, stochastic draws and filters from ordered nodes only.
root=exp/'sz_replan_20261212';source=exp/'sz_time_20261212'
a0=load(road);scenes=read(exp/'ch4_factorial_20261211/runs.json')[::4]
cols='trips planned cargo both km overtime late_return late_cargo duration pax pickup ride either own5 original5 ownEither pickupAll'.split()
def clock(route,k,m,cv=0,j=0,rho=.5):
 u=0;t=dep=max(0,w[route[0],0]-plan[0,route[0]])
 start={};arr={};D=0
 for seq,v in enumerate(route+[0]):
  f=timefactor(26121100+i,j,cv,t,u,v,k,k,seq) if rho==.5 else math.exp(math.sqrt(math.log1p(cv**2))*normal((26121100+i,j,'leg',int(t//30),u,v,k,k,seq))-.5*math.log1p(cv**2))
  t+=m[u,v]*f;D+=km[u,v];u=v
  if not v:break
  arr[v]=t;t=max(w[v,0],t);start[v]=t;t+=3
 z=[1,0,0,0,D,int(t-dep>180.006),int(t>360.006),0,t-dep,0,0,0,0,0,0,0,0]
 P={};bad=False
 for v in route:
  if v>50:continue
  late=start[v]>w[v,1]+.006;bad|=late;z[16]+=late
  if p[v]:
   P[v]=start[v];long=start[v+50]-start[v]-3>min(70,old[v,v+50]+30)+.006
   bad|=long;z[9]+=1;z[10]+=late;z[11]+=long;z[12]+=late or long
   if cv:
    shift=start[v]-target[v]>5.006
    z[13]+=shift;z[14]+=start[v]-orig[v]>5.006;z[15]+=shift or long
  else:
   done=start[v+50]+3<=360.006;drop=arr[v+50]>w[v+50,1]+.006
   z[1]+=1;z[2]+=done;z[3]+=done and not (late or drop);z[7]+=drop
 return z,P,min(360-t,180+dep-t),bad
def setup(rs):
 return {v:t for k,r in enumerate(rs) for v,t in clock(r,k,plan)[1].items()}
def masks(x):
 h=[]
 for k,r in enumerate(x['routes']):
  s=clock(r,k,plan)[2];v=[0,1,s>=4.994,s>=9.994]
  for scale in (1.05,1.10,1.20):
   _,_,margin,bad=clock(r,k,plan*scale);v.extend([margin>=-.006,margin>=-.006 and not bad])
  h.append(v)
 return np.array(h,dtype='d').T
modes='P M0 M5 M10 T5 A5 T10 A10 T20 A20'.split()
def run(x,j,tm,cv=.2,rho=.5):
 tab=np.array([[clock(r,k,tm,cv,j,rho)[0] for k,r in enumerate(rs)] for rs in (x['ref'],x['routes'])],dtype='d')
 return tab[0].sum(0)+mask@(tab[1]-tab[0])
idx=['scenario','arm','scene','rep','mode']
data=pd.read_csv(root/'runs.csv.gz').set_index(idx)[cols[:-1]].sort_index()
assert len(data)==201600 and not data.index.duplicated().any()
ratios=pd.read_csv(source/'sample.csv').query('offset==0.1').set_index('source').multiplier
plans=read(root/'plans.json')
root6=exp/'ch6_20261211'
Q=pd.read_csv(root6/'paired.csv').set_index(['scene','rep','cv'])
R=pd.read_csv(exp/'ch7_20261211/correlation.csv').set_index(['scene','rep','rho'])
rows=[];conf=0
for base in scenes:
 i=base['scene'];km,old,w,p,_=arrays(a0[i]);tt=calibrated(km)
 plan=old;orig=setup(base['ref']);target=orig;mask=masks(base)
 for cv in [0,.1,.2]:
  for j in range(30 if cv else 1):
   trial=run(base,j,old,cv)
   y=Q.loc[i,j,cv]
   for label,line in [('ref_',trial[0]),('mix_',trial[1])]:
    assert np.allclose(line[[2,4,10,11,5,6,7]],[y[label+s] for s in 'freight km pickup ride overtime late_return late_freight'.split()])
   if cv==.2:
    for rho in [0,.5]:
     q=R.loc[i,j,rho];line=trial[1] if rho else run(base,j,old,cv,rho)[1]
     assert np.allclose(line[[2,4,16,11,5,6,7]],q.values[1:]),(i,j,rho,line,q)
 for x in plans:
  if x['scene']!=i:continue
  arm=x['arm'];plan=old if arm in ['frozen','old','oldbuf'] else tt
  target=setup(x['ref']);mask=masks(x)
  runs={'affine':tt,'wide':tt,'half':(old+tt)/2,'early':km*(aff['earlier'][1]+aff['earlier'][0]/np.clip(km,*aff['coverage']))}
  if arm=='frozen':runs.update(old=old,ratio=old*ratios.OD,segment=old*ratios.UTC8)
  for case,m in runs.items():
   for j in range(30):
    for mode,line in zip(modes,run(x,j,m,aff['residual_cv'] if case=='wide' else .2)):
     rows.append([case,arm,i,j,mode,*line])
 print(i,len(rows),flush=True)
D=pd.DataFrame(rows,columns=idx+cols).set_index(idx).sort_index()
X=D.loc[data.index,data.columns]
print('replan max errors',(X-data).abs().max().to_dict());assert np.allclose(X,data,atol=1e-7,rtol=0)
Y=D.xs('frozen',level='arm').reset_index().replace({'scenario':{'old':'orig'}})
keys=['scenario','scene','rep','mode']
F=pd.read_csv(source/'runs.csv').rename(columns={'case':'scenario','plan':'mode','long':'overtime'}).set_index(keys).sort_index()
Y=Y.set_index(keys).sort_index()
Z=Y.xs('P',level='mode')
Y['income']=8*Y.cargo-(Y.km-Z.km)-13.4*(Y.overtime-Z.overtime)
for c in F.columns.intersection(Y.columns):assert np.allclose(Y[c],F[c],rtol=0,atol=1e-7),c
print('time validation',len(Y),len(X),len(Q),len(R))
P=pd.read_csv(exp/'thesis_final_20261212/prices.csv')
r=Y.xs('orig').reset_index()
r=r.join(r[r['mode']=='P'].set_index(['scene','rep'])[['km','overtime']],on=['scene','rep'],rsuffix='_0')
r['km']-=r.km_0;r['overtime']-=r.overtime_0
for mode,grp in P.groupby('plan'):
 y=r[r['mode']==mode]
 M=y[['cargo','km','overtime','late_cargo']].values@(grp[['price','kmCost','overtimeCost','lateCost']].values*[1,-1,-1,-1]).T
 assert np.allclose(M.mean(0),grp['mean']) and np.allclose((M< -1e-6).mean(0),grp.loss)
print('verified price outcomes',len(P))
