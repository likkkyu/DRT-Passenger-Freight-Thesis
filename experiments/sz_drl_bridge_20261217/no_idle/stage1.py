from pilot import *
import random,subprocess,io,numpy as np
from multiprocessing import Pool
ARMS=['I','1234','4321','8765']
def init():
 global M
 M=models()
 for k,v in c.p['config'].items():
  if hasattr(Config,k):assert getattr(Config,k)==v,(k,getattr(Config,k),v)
 assert Config.MIN_ORDERS_PER_DISPATCH==4
 if 'formal' in sys.argv:
  sample=torch.load(D/'sample.pt',map_location='cpu',weights_only=True)
  assert len(c.pool)==128 and sample['seed']==2026121703
  other=torch.load(E/'wtc_fair_20261214/new.pt',map_location='cpu',weights_only=True)
  c.pool.extend(other['data']); c.pool.extend(sample['data'])
  assert len(c.pool)==288 and len({tuple(x['road_node_ids'].tolist()) for x in c.pool})==288
 sub,n,_=prep(c.pool[0])
 for key in M:nn(sub,n,M[key])
def plan(i,a):
 s=c.pool[i]; cfg=c.p['config']; sub,n,keep=prep(s)
 t=time.monotonic()
 engine=c.RoadRouteEngine(sub,cfg,c.p['profile'],vehicles=9)
 if a=='I': raw=make_start(engine);forced=0;seq=None
 else:raw,forced,seq=nn(sub,n,M[a])
 init_t=time.monotonic()-t
 def check(routes):
  z=audit_routes(sub,routes,cfg,vehicles=9)
  cost=engine.cost(routes)
  assert z['valid'] and cost is not None and z['completed']==cost['completed'],(i,a,z)
  assert all(len(r)>=8 for r in routes) and len(routes)<=9
  return cost
 def mapped(routes):
  return [[keep[(v-1)%n]+1+50*(v>n) for v in r] for r in routes]
 pre=check(raw)
 assert n==forced+seq.count(2*n+1)+pre['completed'],(i,a,n,forced,seq,pre)
 if 'formal' in sys.argv:
  old=c.read(D.parent/'plans'/f'{i}.json')[a]
  if old['raw']==mapped(raw):
   assert old['initial']==pre
   return dict(old,seq=seq,forced=forced,init_s=init_t,reused_search=True)
 eng=c.RoadRouteEngine(sub,cfg,c.p['profile'],vehicles=9)
 sol=solve(eng,raw,1234,60.,50)
 rs=sol['routes']; post=check(rs)
 assert post['objective']<=pre['objective']+1e-6
 assert sol['iterations']==50 or not rs
 x=dict(scene=i,key=a,cargo=[v+1 for v in range(50) if v not in keep],ref=mapped(rs),raw=mapped(raw),seq=seq,forced=forced,initial=pre,after=post,init_s=init_t,lns_s=sol['seconds'],steps=sol['iterations'],passengers=n)
 if len(rs)<2:return dict(x,bad=1.,reason='too_few_trips')
 f=io.StringIO()
 print(i,len(rs),file=f)
 for r in x['ref']:print(len(r),*r,file=f)
 for arr in c.setup(x):np.savetxt(f,arr,fmt='%.15g')
 t=time.monotonic()
 ans=subprocess.check_output([str(D/'plan'),'24000','2'],input=f.getvalue(),text=True,timeout=45).split()
 assert int(ans[0])==i
 seq=list(map(int,ans[3:]));b=[]
 while seq:
  q=seq.pop(0);b.append(seq[:q]);seq=seq[q:]
 assert len(b)==len(rs) and sorted(sum(b,[]))==sorted(sum(x['ref'],[])) and min(map(len,b))>=8
 x.update(buffer=b,bad=float(ans[1]),soft=float(ans[2]),plan_s=time.monotonic()-t)
 audit(i,x)
 return x
def audit(i,x):
 d,m,h,a=c.setup(x)
 seen=set();bad=0.
 for r in x['buffer']:
  live={};u=0;t=dep=max(0,a[r[0],0]-m[0,r[0]])
  for v in r:
   t=max(t+m[u,v],a[v,0]);u=v
   if v<=50:
    assert v not in seen and a[v,2]>0
    seen.add(v);live[v]=t+3
    bad+=max(0,t-a[v,1]-.006)+5*max(0,len(live)-6)
   else:bad+=max(0,t-live.pop(v-50)-min(70,h[v-50,v]+30)-.006)
   bad+=5*max(0,round(sum(a[j,2] for j in live))-15);t+=3
  assert not live
  bad+=max(0,t+m[u,0]-min(360,dep+180)-.006)
 assert np.isclose(x['bad'],bad,rtol=1e-5,atol=1.e-6) and len(seen)==x['after']['completed']
def one(i):
 path=D/('plans' if 'formal' in sys.argv else 'dev')/f'{i}.json'
 if path.exists():return i
 keys=ARMS.copy();random.Random(261217+i).shuffle(keys)
 out={'I':c.read(D.parent/('plans' if 'formal' in sys.argv else 'dev')/f'{i}.json')['I']}
 for k in keys:
  if k!='I':out[k]=plan(i,k)
 tmp=path.with_suffix('.part')
 tmp.write_text(json.dumps(out,allow_nan=False));tmp.rename(path)
 return i
if __name__=='__main__':
 if 'formal' not in sys.argv:
  init()
  for i in [6,12,13]: print(one(i),flush=True)
 else:
  init()
  with Pool(4,initializer=init) as pool:
   for j,i in enumerate(pool.imap_unordered(one,range(224,288))):print(j+1,64,i,flush=True)
