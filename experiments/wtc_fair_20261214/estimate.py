from analysis import *
lock=json.loads(Path('lock.json').read_text())
assert all(sha(f)==h for f,h in lock['input_hashes'].items())
out=[]
def boot(x):
 m,n,k,d=x.shape
 assert n==30
 rng=np.random.default_rng(261212)
 I=rng.integers(m,size=(10000,m,1))
 b=[]
 for i in range(0,10000,100):
  index=(I[i:i+100]*n+rng.integers(n,size=(100,m,n))).reshape(100,-1)
  W=np.stack([np.bincount(z,minlength=m*n) for z in index])
  b.append((redacted@example.org(m*n,-1)/(m*n)).reshape(100,k,d))
 return np.concatenate([x.mean((0,1))[None],*b])
def fields(y):
 z=np.array(y,copy=True)
 z[:,5]=100*y[:,5]/y[:,6];z[:,7]=100*y[:,7]/y[:,8]
 return z
def record(a,mode,kind,policy,goal=0,adj=False):
 for col,v in zip(cols+['share'],a.T):
  if col in ('trip','pax'):continue
  ok=np.isfinite(v[1:])
  ci=[np.nan]*4
  if ok.mean()>=.95 and np.isfinite(v[0]):
   ci=np.quantile(v[1:][ok],[.025,.975,.025/3,1-.025/3])
  if np.isfinite(ci).all():assert ci[2]<=ci[0]<=ci[1]<=ci[3]
  out.append([mode,kind,policy,goal,dict(paxok='pax_pct',overtime='over_pct').get(col,col),v[0],*ci[:2],*(ci[2:] if adj else [np.nan]*2),ok.mean()])
def standardize(mode):
 x,n=sample(mode)
 t=boot(x);b=t[:,n.index('T10'),0]
 assert np.all(b>0)
 def scale(a):return np.column_stack([fields(a),a[:,0]/b*100])
 V={k:scale(t[:,j]) for j,k in enumerate(n)}
 for k,v in V.items():record(v,mode,'level',k)
 for j,k in enumerate(sets['J'][1:]):
  record(V[k]-V['T10'],mode,'vs_off',k)
  record(V[k]-V[sets['J'][j]],mode,'step',k)
 if mode!='fresh':return
 diagnostics=[]
 for target in targets:
  for kind in ('frozen','standard'):
   val={}
   for g in sets:
    if kind=='standard':
     w=mix(t,g,target)
    else:
     z=lock['weights'][str(target)][g]
     if z is None:continue
     w=np.tile(np.array([z.get(k,0.) for k in n]),(len(t),1))
    diagnostics.append((target,kind,g,json.dumps({k:round(a,9) for k,a in zip(keys,w[0]) if np.isfinite(a) and a})))
    y=scale(np.einsum('nk,nkj->nj',w,t))
    if kind=='standard':assert np.nanmax(abs(y[:,-1]-target*100),initial=0)<1.e-8
    record(y,mode,kind,g,target)
    val[g]=y
   if 'J' not in val:continue
   for g in 'TMF':
    if g not in val:continue
    record(val['J']-val[g],mode,kind+'_diff','J-'+g,target,kind=='frozen' and target==.85)
 pd.DataFrame(diagnostics,columns=['target','type','strategy','weights']).to_csv('weights.csv',index=False)
for mode in sys.argv[1:] or ['dev','check','fresh']:standardize(mode)
df=pd.DataFrame(out,columns=['mode','kind','policy','goal','metric','mean','lo','hi','sim_lo','sim_hi','support'])
df.to_csv('estimates.csv',index=False)
if 'fresh' in df['mode'].values:
 fair=df[(df.goal==.85)&(df.kind=='frozen')&(df.metric=='share')].set_index('policy')
 assert len(fair)==4
 print('primary volume',fair[['mean','lo','hi']].round(4))
 diff=df[(df.goal==.85)&(df.kind=='frozen_diff')&(df.metric=='share')].set_index('policy')
 for g in 'TMF':
  print('matched J vs',g,all(l>=a-5 and h<=a+5 for l,h,a in [(*fair.loc[k,['lo','hi']],85) for k in ['J',g]]+[(*diff.loc['J-'+g,['lo','hi']],0)]))
 print(df[(df.goal==.85)&df.kind.str.endswith('diff')&df.metric.isin(['loss','share'])].round(5).to_string(index=False))
 print(df[(df['mode']=='fresh')&(df.kind=='level')&df.policy.isin(['B']+sets['J'])].pivot(index='policy',columns='metric',values='mean').round(5).to_string())
