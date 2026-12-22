from audit_dynamic import *
draw=np.random.default_rng(261212).integers(0,32,(10000,32))
def ci(x):
 y=np.asarray(x);assert y.shape==(32,)
 return [float(y.mean()),*np.quantile(y[draw].mean(1),[.025,.975])]
out=[]
for b in (500,1500):
 d=pd.read_csv(f'control{b}.csv')
 for g in (0,1):
  left=d.query('arm=="insertion" and guard==@g').set_index('scene').sort_index()
  for name,Y in [('vehicle',d.query('arm=="resequence"')),('pool',pd.read_csv(f'wide{b}.csv'))]:
   r=Y[Y.guard==g].set_index('scene').sort_index()
   assert left.index.equals(r.index)
   for key in ['dyn','dynF','allOK']:
    out.append([b,g,name,key,left[key].sum(),r[key].sum(),*ci(r[key]-left[key])])
x=pd.DataFrame(out,columns='budget guard order metric baseline tested mean lo hi'.split());x.to_csv('contrast_budget.csv',index=False)
print(x[x.metric=='dyn'].to_string(index=False))
f=pd.read_csv('factorial10.csv')
for a,b in [(0,0),(0,1),(1,0),(1,1)]:
 t=f.query('add==@a and reorder==@b');print(a,b,t[['n','old','new','km','pwait']].mean().tolist())
for u,v in [((0,1),(0,0)),((1,0),(0,0)),((1,1),(1,0))]:
 z=f.pivot_table(index='scene',columns=['add','reorder'],values='n')
 print(u,v,ci(z[u]-z[v]))
A=pd.read_csv('verified_events.csv')
print('D0',ci(A.query('tag=="fixed" and arm=="D1-SP"').dyn.values-A.query('tag=="fixed" and arm=="D0"').dyn.values))
for layer in ['stability','joint']:
 y=A.query('tag==@layer and (cv==0 or cv==20)').pivot_table(index='scene',columns='arm',values=['dyn','allOK'])
 for k in ['dyn','allOK']:
  print(layer,k,ci(y[k]['D2-SP-5']-y[k]['D1-SP-5']))
D=pd.read_csv(exp/'sz_replan_20261212/runs.csv.gz').query('scenario=="affine" and arm=="buffer"').set_index(['mode','scene','rep']).sort_index()
D=D.select_dtypes(include='number')
q=D.loc['M10']-D.loc['P'];q['full']=q.cargo*8-q.km-q.overtime*13.4;q['timely']=q.both*8-q.km-q.overtime*13.4
rng=np.random.default_rng(261212);ii=rng.integers(32,size=(10000,32,1));jj=rng.integers(30,size=(10000,32,30))
for k in ['duration','full','timely']:
 y=q[k].values.reshape(32,30)
 print(k,y.mean(),np.quantile(y[ii,jj].mean((1,2)),[.025,.975]))
print('break per hour',60*q.full.mean()/q.duration.mean())
print('loss when delivering',(q.query('cargo>0').full< -1e-6).mean())
print('5-min early:')
for mode in ('P','M0'):
 h=pd.read_csv(exp/'sz_replan_20261212/bookings.csv.gz').query('arm=="buffer" and mode==@mode')
 for k in ['original','target']:
  print(mode,k,len(h),sum(h.start-h[k]>5.006),sum(h[k]-h.start>5.006),max(h[k]-h.start))
samp=load(src/'dynamic_equal_epoch_budget_20261127/cases.pt')
stats=[];obs=defaultdict(list)
for i,s in enumerate(samp):
 _,m,w,p,_=arrays(s)
 for j in range(30):
  for kind in ('joint','reserve'):
   z=read(exp/f'ch6_joint_20261211/raw/{kind}_{i}_{j}_20.json.gz')
   for arm,r in z['results'].items():
    if arm not in ('D2-SP-5','R5','R10','R20','D1-SP-5'):continue
    e={v['node']:v for v in r['log'] if v['event']=='service'};u=0;early=0;late=0;any5=0
    for key,t in r['promises'].items():
     v=int(key);a,b=e[v],e[v+50];dev=a['start']-t['pickup_start'];ride=b['start']-a['finish']
     ok=a['start']<=w[v,1]+.006 and b['arrival']<=w[v+50,1]+.006 and b['finish']<=360+1e-7
     if p[v]:
      obs[arm].append(ride);early+=dev< -5.006;late+=dev>5.006
      ok=ok and ride<=min(70,m[v,v+50]+30)+.006 and dev<=5.006
      any5+=abs(dev)>5.006
     u+=int(ok)
    stats.append([arm,i,j,u,early,late,any5,len(r['promises'])])
T=pd.DataFrame(stats,columns='arm scene rep full early late either accepted'.split())
T.to_csv('service_by_run.csv',index=False)
for arm,group in T.groupby('arm'):
 print(arm,'pax',len(obs[arm]),'ride',np.percentile(obs[arm],[50,95,100]),'attained',group.full.sum(),group.accepted.sum(),100*group.full.sum()/group.accepted.sum(),'early/late',group.early.sum(),group.late.sum(),'either%',100*group.either.sum()/len(obs[arm]))
