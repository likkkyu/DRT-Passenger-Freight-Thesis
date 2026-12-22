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
old=E/'wtc_guard_20261214'
data=json.loads((old/'fixed.json').read_text())
def fresh():
 import torch
 ext=torch.load(N/'new.pt',weights_only=True,map_location='cpu')['data']
 assert len(o.samples)==len(ind.samples)==128
 o.samples.extend(ext);ind.samples.extend(ext)
 data.extend(json.loads((N/'fixed.json').read_text()))
if 'fresh' in sys.argv: fresh()
ok=[q for q in data if not q['bad']]
o.scenes=ok
for x in ok:o.plans[x['scene'],'buffer']=ind.refs[x['scene'],'buffer']=x['buffer']
class Guard(F):
 def _guard_candidate(self,now,vehicle,cert,source,route):
  if cert.returned>min(360.,vehicle.trip_departure+180.)-self.reserve+.0060001:return False
  if any(t>self.service_promises[v]['pickup_start']+tol+.0060001 for v,t in zip(cert.nodes,cert.starts) if v<=50 and self.sample['node_type'][v-1]==1):return False
  if scheme=='T':return True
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
  if scheme=='M':return not new or min(new.values())+.0060001>=min(min(self.base.values()),eta)
  if scheme=='F':return all(z+.0060001>=eta for z in new.values())
  assert scheme=='J'
  return all(new[v]+.0060001>=min(z,eta) for v,z in self.base.items())
o.Online=Guard
orig_setup=o.setup;orig_cal=ind.calibrated
def alternate(x):
 d,m,h,a=orig_setup(x);return d,(m+h)/2,h,a
arms=['B','T10','T12','T14','T16','T18','T20']+[g+str(i) for g in 'MFJ' for i in range(6)]
def configure():
 global tol
 tol=ind.tol=5;ind.half_mode=False;Guard.lead=0
def trial(i,j,k,fast=True):
 global eta,scheme
 scheme=ind.scheme=k[0] if k!='B' else 'T'
 eta=ind.eta=0 if scheme=='T' else int(k[1:])
 r=0 if k=='B' else int(k[1:]) if scheme=='T' else 10
 x=o.simulate(i,j,'B1' if k=='B' else 'B3',cv=.2,reserve=r,limit=1500,fast=fast)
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
def job(inp):
 i,mode=inp
 configure()
 path=N/mode/f'{i:03}.gz'
 names=['B','T10']+['J'+str(z) for z in range(6)] if mode=='check' else arms
 if path.exists():
  saved=json.load(gzip.open(path))
  assert [(x['rep'],x['policy']) for x in saved]==[(j,k) for j in range(30) for k in names]
  return i
 legacy=json.load(gzip.open(old/mode/f'{i:03}.json.gz')) if mode!='fresh' else None
 rows=[]
 for j in range(30):
  for k in names:
   x=trial(i,j,k)
   r,v=audit(x)
   H=hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
   if legacy and k in ['B','T10','T20','J2']:
    z=next(z for z in legacy[j] if z[0]['policy']==dict(B='P',T10='T10',T20='T20',J2='J')[k])
    assert H==z[3],(i,j,k)
   if k=='B':b=v;ref=r.copy();assert r['trip']==len(ind.refs[i,'buffer'])
   assert set(v)==set(b) and all(abs(v[u][3]-b[u][3])<1.e-7 for u in v)
   assert r['trip']==ref['trip'] and len(x['choices'])==r['accepted']
   loss=[u for u in v if b[u][0]>v[u][0]]
   gain=[u for u in v if b[u][0]<v[u][0]]
   assert len(loss)-len(gain)==ref['paxok']-r['paxok']
   dh=(r['duration']-ref['duration'])/60
   cash=8*r['cargo']-(r['km']-ref['km'])-13.4*(r['overtime']-ref['overtime'])
   r.update(policy=k,loss=len(loss),gain=len(gain),net=len(loss)-len(gain),money=cash,money10=cash-10*dh,dh=dh,
     digest=H,lost=loss,recovered=gain,choices=x['choices'],ride10=sum(v[u][2]>b[u][2]+10 for u in v))
   rows.append(r)
 tmp=path.with_suffix('.part')
 with gzip.open(tmp,'wt',compresslevel=2) as f:json.dump(rows,f,allow_nan=False,default=lambda v:v.item())
 tmp.replace(path)
 return i
if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='test':
  configure()
  for k in ('J0','T10','M2','F2','J2','B'):
   a=trial(5,0,k);assert a==trial(5,0,k,False)
   row,v=audit(a)
   print(k,row['paxok'],row['both'],flush=True)
  assert len(arms)==25
 else:
  assert mode in ('dev','check','fresh')
  if mode=='fresh':assert (N/'lock.json').exists()
  (N/mode).mkdir(exist_ok=True)
  ids=[x['scene'] for x in ok if x['group']==mode]
  assert ids
  start=time.monotonic()
  with Pool(int(sys.argv[2])) as pool:
   for n,i in enumerate(pool.imap_unordered(job,[(i,mode) for i in ids]),1):
    print(mode,n,len(ids),i,round(time.monotonic()-start,1),flush=True)
