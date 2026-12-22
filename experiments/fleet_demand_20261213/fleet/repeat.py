"""Same ordered insertions, with and without a limit on the number of vehicles."""
from pathlib import Path
import sys, json, gzip, math, time, csv
from functools import lru_cache
from statistics import fmean
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
from road_route_engine import RoadRouteEngine
if not __debug__:raise RuntimeError('Enable assertions')
def data():
 return json.loads(gzip.decompress((base/'cases.gz').read_bytes()))
def need(blocks):
 return max(sum(a<=t<b+5/60 for a,b in blocks) for t,_ in blocks)
def qt(x,q=.9):
 a=sorted(x);i=q*(len(x)-1);k=int(i)
 return a[k]+(a[min(k+1,len(x)-1)]-a[k])*(i-k)
def write(path,rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def scene(x,c):
 e=RoadRouteEngine(x['s'],c,{},9)
 ref=list(map(tuple,x['ref']));w=e.s['time_windows'];tr=e.travel
 @lru_cache(maxsize=25000)
 def state(r):
  v=e.route(r)
  if not v:return None
  t=dep=max(10,w[r[0]-1][0]-tr[0][r[0]])
  u=0;p={};at={};freight={}
  for j in r:
   arr=t+tr[u][j];start=max(arr,w[j-1][0]);t=start+.05
   if j<=50:at[j]=start
   elif e.s['node_type'][j-1]==1:
    p[j-50]=(60*(at[j-50]-w[j-51][0]),60*(start-(at[j-50]+.05)))
   else:freight[j-50]=arr<=w[j-1][1]+.0001
   u=j
  return (dep,t+tr[u][0]),p,freight,v['energy'],v['distance']
 blocks=[state(q)[0] for q in ref];cap=need(blocks)
 initial={k:v for q in ref for k,v in state(q)[1].items()}
 km0=sum(state(q)[4] for q in ref);en0=sum(state(q)[3] for q in ref)
 res=[];routes=[];rejects=[]
 for key,rep,level,orders,truth in requests(x):
  b,h=map(int,key.split('_'))
  for fixed in ([0,1] if key=="5_999" else [1]):
   curr=ref.copy();periods=blocks.copy()
   tried=feasible=passengerOK=blocked=0
   for order in orders:
    best=None;fails=0
    for k,r in enumerate(curr):
     orig=state(r)
     for i in range(len(r)+1):
      for j in range(i,len(r)+1):
       trial=r[:i]+(order,)+r[i:j]+(order+50,)+r[j:]
       tried+=1
       y=state(trial)
       if not y:continue
       feasible+=1
       if any(t-initial[z][0]>b+.006 or u-initial[z][1]>h+.006 for z,(t,u) in y[1].items()):continue
       passengerOK+=1
       if fixed and need(periods[:k]+[y[0]]+periods[k+1:])>cap:
        fails+=1;blocked+=1;continue
       cand=(y[3]-orig[3],k,trial)
       if best is None or cand<best:best=cand
    if best:
     _,k,r=best;curr[k]=r;periods[k]=state(r)[0]
    elif fails:rejects.append(dict(scene=x['i'],key=key,order=order,blocked=fails))
   v=[state(q) for q in curr]
   pax={k:p for y in v for k,p in y[1].items()}
   freight={k:p for y in v for k,p in y[2].items()}
   assert pax.keys()==initial.keys() and (not fixed or need(periods)<=cap)
   delta=[[max(0,pax[k][z]-initial[k][z]) for k in initial] for z in [0,1]]
   delay,ride=map(fmean,delta);w90,r90=map(qt,delta)
   km=sum(y[4] for y in v)-km0;energy=sum(y[3] for y in v)-en0
   if not fixed:
    assert list(map(list,curr))==truth['routes'],(x['i'],key)
    assert tried==truth['counts'][0] and passengerOK==truth['counts'][-1] and len(freight)==truth['cargo']
    assert all(abs(a-b)<1e-6 for a,b in zip([km,delay,ride,w90,r90],[truth['km']]+truth['delay']+truth['p90']))
   row=dict(rep=rep,level=level,scene=x['i'],key=key,fixed=fixed,passengers=len(initial),trips=len(ref),orders=len(orders),
    cap=cap,need=need(periods),extra=max(0,need(periods)-cap),done=len(freight),ok=sum(freight.values()),
    delay=delay,ride=ride,w90=w90,r90=r90,km=km,energy_cost=energy,tried=tried,feasible=feasible,passengerOK=passengerOK,blocked=blocked)
   res.append(row);routes.append(dict(orders=orders,rep=rep,level=level,scene=x['i'],key=key,fixed=fixed,routes=curr))
 state.cache_clear()
 return res,routes,rejects

import random
def requests(x):
 i=x['i'];w=x['s']['time_windows']
 for rep in range(30):
  c=sorted(x['orders'])
  random.Random(261210+i+rep*1000).shuffle(c)
  for level in (50,75,100):
   if level==100 and rep:continue
   orders=sorted(c[:round(len(c)*level/100)],key=lambda j:(w[j-1][1],j))
   truth=archive[i,rep,level]
   assert orders==truth['orders'] and truth['passenger_routes']==x['ref']
   for key in ['5_999','5_5','0_0']:
    yield key,rep,level,orders,truth
if __name__=='__main__':
 target=Path(sys.argv[1]);target.mkdir(exist_ok=False)
 archive={(r['scene'],r['rep'],round(r['f']*100)):r for r in json.loads(Path('experiments/verification_20261212/nested.json').read_text())}
 assert len(archive)==2880
 results=[];routes=[];d=data();start=time.monotonic()
 for case in d['scenes']:
  r,t,k=scene(case,d['cfg']);results.extend(r);routes.extend(t)
  print(case['i'],len(results),round(time.monotonic()-start,1),flush=True)
 assert len(results)==32*61*4
 write(target/'results.csv',results)
 (target/'routes.gz').write_bytes(gzip.compress(json.dumps(routes,separators=(',',':')).encode(),mtime=0))
