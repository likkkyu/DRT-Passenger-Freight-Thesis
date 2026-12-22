from audit_dynamic import *
import re
R=load(road);episodes=load(src/'dynamic_equal_epoch_budget_20261127/cases.pt')
assert len(open('cpp.log').read().strip().splitlines())==26
assert len(list(Path('extra_events').glob('*.gz')))==480
assert all(z.rstrip().endswith(' 0') for z in open('suite.log'))
for file in Path('baseline').glob('*.csv'):assert file.read_bytes()==Path(file.name).read_bytes()
for f in Path('extra_events').glob('*.gz'):
 d=read(f);assert max(d['trials'])<=(500 if '-500-' in f.name else 1500)
D=read(exp/'revision_20261211/runs.json')
for x in D:
 a=arrays(R[x['scene']]);v,z,g,*_=replay(a,x['routes']);assert diff(replay(a,x['ref'])[1],z)[:,0].max()<=5.006001
 assert len(g)==x['old'][0]+x['new'][0]
print('detour',len(D))
X=read(exp/'verification_20261212/nested.json')
for j in range(0,len(X),3):
 a,b,c=X[j:j+3];assert set(a['orders'])<=set(b['orders'])<=set(c['orders'])
X=pd.DataFrame(X).groupby(['rep','f'])[['cargo','offered']].sum()
assert (X.cargo.unstack().diff(axis=1).iloc[:,1:]>0).all().all() and ((X.cargo/X.offered).unstack().diff(axis=1).iloc[:,1:]<0).all().all()
print('nested',X.groupby('f').mean())
print('legacy first trips')
old=src/'dynamic_reserved_start_factorial_20261204';assert read(old/'protocol.json')['lns_iterations']==50
openings=0
for i,s in enumerate(episodes):
 a=arrays(s);rel,dead=flow(a,27112732+i)
 for row in read(old/f'scene_{i:03}.json'):
  rs=[v for v in row['routes'] if v]
  if rs:replay(a,rs)
  assert len(rs)<=5 and all(rel[v]==0 for r in rs for v in r if v<=50);openings+=1
print(openings)
total=Counter();comp=[];times=defaultdict(list)
for i in range(32):
 d=read(exp/f'ch5_20261210/fixed{i}.json');ps={v for r in d['initial'] for v in r if v<=50 and d['types'][v-1]};only={};pre={}
 for arm,r in d['results'].items():
  log=r['log'];sv={e['node']:e for e in log if e['event']=='service'};times[arm].extend(e['elapsed_seconds']*1000 for e in r['epochs'])
  pre[arm]={v:(sv[v]['start'],sv[v+50]['start']-sv[v]['finish']) for v in ps}
  only[arm]={e['order']:int('plan_pool' in e) for e in log if e['event']=='accept' and d['rel'][str(e['order'])]>0}
 for key in range(1,51):
  if d['rel'][str(key)]>0:total[only['D0'].get(key,-1),only['D1-SP'].get(key,-1)]+=1
 for v in ps:comp.append(np.maximum(0,np.array([pre[k][v] for k in ['D1-SP','D2-SP']])-pre['D0'][v]))
print('5-1a',total)
print('5-2',len(comp),np.mean(comp,0),np.sum(np.array(comp)>.006,0))
for k,v in times.items():print('5-3',k,len(v),sum(t>50 for t in v),np.percentile(v,[95,100]))
assert len(comp)==298 and sum(total.values())==800
t=pd.read_csv('verified_events.csv')
q=t.query('tag=="joint" and cv==20').set_index(['arm','scene','rep']).sort_index()
a=q.loc['D2-SP-5'];b=q.loc['D1-SP-5']
print('6-3b',a.joint.sum(),a.accepted.sum(),a.joint.sum()/a.accepted.sum())
rng=np.random.default_rng(261211);ii=rng.integers(32,size=(10000,32,1));jj=rng.integers(30,size=(10000,32,30))
for key in ('dyn','dynF','dynOK','allOK'):
 y=(a[key]-b[key]).values.reshape((32,30))
 print(key,y.sum(),y.mean(),np.percentile(y[ii,jj].mean((1,2)),[2.5,97.5]))
for key in ['D2-SP-5','R5','R10','R20']:
 x=t.query('cv==20 and arm==@key and tag in ["joint","reserve"]').sort_values(['scene','rep'])
 assert len(x)==960
 d=x.set_index(['scene','rep'])-a if False else x.set_index(['scene','rep']).select_dtypes('number')-a.select_dtypes('number')
 prof=8*d.cargoDone-d.km-13.4*d.long
 print('6-9',key,d.pax.mean(),d.cargoDone.mean(),prof.mean(),(prof+8*d.pax).mean())
v=pd.read_csv(exp/'ch7_20261211/promise.csv')
late=v.actual>v['first']+10.006;pred=v.leg_departure_forecast>v['first']+10.006
print('first,last,actual',len(v),late.sum(),(late&pred).sum(),(~late&pred).sum())
print('6-6a')
v=pd.read_csv(exp/'verification_20261212/opening.csv.gz')
assert len(v)==35760 and not v.duplicated(['scene','rep','order','arm']).any()
print(v.groupby('arm')[['late','long','either']].sum())
p=pd.read_csv(exp/'thesis_final_20261212/prices.csv');print('P best',p.query('plan=="P" and best==1').shape)
refs=set()
for line in open('text.txt'):
 n,content=line.split(' ',1) if ' ' in line else (line,'')
 if not n.isdigit() or not 99<=int(n)<=594:continue
 for q in re.findall(r'\[([0-9,]+)\]',content):
  refs.update(int(v) for v in q.split(',') if v)
print('numbering check',sorted(set(range(1,32))-refs))
