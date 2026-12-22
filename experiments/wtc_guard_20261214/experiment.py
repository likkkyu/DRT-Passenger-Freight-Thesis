import sys,json,gzip,runpy,time,hashlib,copy
from pathlib import Path
from multiprocessing import Pool
N=Path(__file__).resolve().parent
E=N.parent
sys.path.insert(0,str(E/'promise_floor_20261213'))
p=runpy.run_path(str(E/'promise_floor_20261213'/'run.py'))
import independent as ind
o=p['orig'];F=p['Floor']
from dynamic_suffix import replay_suffix,SuffixPlan
data=json.loads((N/'fixed.json').read_text())
ok=[q for q in data if not q['bad']]
o.scenes=ok
for x in ok:o.plans[x['scene'],'buffer']=ind.refs[x['scene'],'buffer']=x['buffer']
class Guard(F):
 def _guard_candidate(self,now,vehicle,cert,source,route):
  if cert.returned>min(360.,vehicle.trip_departure+180.)-self.reserve+.0060001:return False
  if any(t>self.service_promises[v]['pickup_start']+tol+.0060001 for v,t in zip(cert.nodes,cert.starts) if v<=50 and self.sample['node_type'][v-1]==1):return False
  if not eta:return True
  state=self._current_state(vehicle,now)
  key=state,tuple(vehicle.remaining)
  def margin(z):
   finish={i.order:i.pickup_finish for i in state.onboard};a={}
   for v,t,arrival in zip(z.nodes,z.starts,z.arrivals):
    if self.sample['node_type'][v-1]!=1:continue
    hi=(self.sample['time_windows'][v-1][1]-10)*60
    if v<=50:
     finish[v]=t+3
     a[v]=min(hi,self.service_promises[v]['pickup_start']+tol)-t
    else:
     a[v]=min(70,self.engine.dynamic_times.direct[v-50][v]+30)-(t-finish[v-50])
     a[-v]=hi-arrival
   return a
  if getattr(self,'last',None)!=key:
   self.base=margin(replay_suffix(self.engine,state,SuffixPlan(None,None,key[1]),4));self.last=key
  new=margin(cert)
  assert self.base.keys()==new.keys()
  return all(new[v]+.0060001>=min(z,eta) for v,z in self.base.items())
o.Online=Guard
orig_setup=o.setup;orig_cal=ind.calibrated
def alternate(x):
 d,m,h,a=orig_setup(x);return d,(m+h)/2,h,a
arms={'P':('B1',0,0),'I':('B2',0,0),'R':('B3',0,0),'T10':('B3',10,0),'T20':('B3',20,0),'G':('B3',0,2),'J':('B3',10,2),'I20':('B2',20,0)}
for e in [1,3,4]:arms['G'+str(e)]=('B3',0,e)
for r in [5,15]:arms['T'+str(r)]=('B3',r,0)
def configure(mode):
 global tol,cv,limit
 tol=int(mode[1:]) if mode.startswith('p') else 5
 cv=float(mode[1:])/10 if mode.startswith('v') else .2
 limit=6000 if mode=='wide' else 1500
 ind.tol=tol
 o.setup=alternate if mode=='half' else orig_setup
 ind.half_mode=(mode=="half")
 o.RELEASE=ind.RELEASE=int(mode=='stream')
 p['basecase'].cache_clear();ind.inputs.cache_clear()
def trial(i,j,k,fast=True):
 global eta
 a,r,eta=arms[k];ind.eta=eta;Guard.lead=0
 x=o.simulate(i,j,a,cv=cv,reserve=r,limit=limit,fast=fast)
 return json.loads(json.dumps(x))
def audit(x):
 x['lead']=0
 row,_=ind.verify(x)
 i=x['i'];_,h,_,w,pa,_,_,target,dep,ref=ind.inputs(i,'B')
 s={z['node']:z for z in x['log'] if z['event']=='service'}
 v={}
 for u,t in target.items():
  a=s[u];b=s[u+50]
  dt=b['start']-a['finish']
  y=a['start']<=min(w[u,1],t+tol)+.006 and b['arrival']<=w[u+50,1]+.006 and b['finish']<=360.006 and dt<=min(70,h[u,u+50]+30)+.006
  v[u]=[int(y),a['start']-t,dt,t]
 assert sum(z[0] for z in v.values())==row['paxok']
 return row,v
def pair(job):
 i,j,mode=job
 names=list(arms) if mode=='dev' else list(arms)[:7] if mode=='check' else ['P','R','T10','G','J']
 rows=[]
 for k in names:
  x=trial(i,j,k)
  row,v=audit(x)
  if k=='P':b=v;ref=row
  assert {u:z[3] for u,z in b.items()}=={u:z[3] for u,z in v.items()}
  losses={u:z for u,z in v.items() if b[u][0] and not z[0]}
  gain=sum(1 for u,z in v.items() if not b[u][0] and z[0])
  assert gain-len(losses)==row['paxok']-ref['paxok']
  row.update(policy=k,mode=mode,loss=len(losses),gain=gain,delays=sum(z[1]>tol+.006 for z in losses.values()),safe=int(not (ref['overtime']+ref['late_return']+row['overtime']+row['late_return'])),dkm=row['km']-ref['km'],dh=(row['duration']-ref['duration'])/60,do=row['overtime']-ref['overtime'])
  rows.append((row,losses,x['choices'],hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()))
 return rows
def work(job):
 i,mode=job
 dest=N/mode/f'{i:03}.json.gz'
 if dest.exists():
  assert len(json.load(gzip.open(dest)))==(30 if mode in ['check','dev'] else 10)
  return i
 configure(mode)
 result=[pair((i,j,mode)) for j in range(30 if mode in ['check','dev'] else 10)]
 tmp=dest.with_suffix('.tmp')
 with gzip.open(tmp,'wt',compresslevel=2) as f:json.dump(result,f,allow_nan=False,default=lambda v:v.item())
 tmp.replace(dest);return i
if __name__=='__main__':
 if sys.argv[1]=='test':
  for mode,i,k in [('dev',30,'G'),('check',0,'J'),('half',12,'G'),('p3',41,'G'),('dev',77,'J')]:
   configure(mode);x=trial(i,4,k);assert x==trial(i,4,k,False);audit(x);print(mode,i,k,len(x['choices']),flush=True)
  configure('dev')
  for i,j in [(30,4),(6,1)]:
   old=json.load(gzip.open(E/'promise_floor_20261213'/'raw'/f'{i:03}_{j:02}.json.gz'))
   for k in ['P','R','T20','I']:
    x=trial(i,j,k);r,_=audit(x)
    q=next(z for z in old if z[0]['arm']==r['arm'] and z[0]['reserve']==r['reserve'] and z[0]['lead']==0)
    assert q[2]==x['choices'] and all(r[u]==q[0][u] for u in r)
  print('original matched')
 else:
  tasks=[]
  for mode in sys.argv[1:]:
   (N/mode).mkdir(exist_ok=True)
   tasks.extend((x['scene'],mode) for x in ok if x['group']==('check' if mode=='check' else 'dev'))
  t=time.monotonic()
  with Pool(5) as pool:
   for n,i in enumerate(pool.imap_unordered(work,tasks),1):
    if n%5==0 or n==len(tasks):print(n,len(tasks),i,round(time.monotonic()-t,2),flush=True)
