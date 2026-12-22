"""Separate planning alternatives. Keep initial pickup reference across all comparisons."""
from pathlib import Path
import sys,gzip,json,time,csv,copy,types,runpy,hashlib
from multiprocessing import Pool
g=Path(__file__).resolve().parent;n=g.parent/'promise_floor_20261213'
sys.path.insert(0,str(n))
mod=runpy.run_path(str(n/'run.py'))
orig=mod['orig']
import crosscheck as ck
from accel import accelerate
plans={x['scene']:x for x in json.loads((g/'alternatives.json').read_text()) if x['main'] and x['delta']==5}
def reduced(i,j,arm,r):
 engine,cal,_,rel0,dead0=orig.case(i)
 d,h,m,w,p,f,flow,tar,dep,ref=ck.inputs(i,'B')
 z=plans[i];ids=[k for k in range(len(ref)) if k!=z['remove']]
 rs=z['routes'];drop=set(z['unserved'])
 target={v:t for v,t in tar.items() if v not in drop}
 rel={v:t for v,t in rel0.items() if v not in drop}
 dead={v:dead0[v] for v in rel}
 real={v:t for v,t in flow.items() if v not in drop}
 assert set(v for line in rs for v in line if v<=50)==set(target)
 engine.s=copy.copy(engine.s)
 tw=engine.s['time_windows']=[list(x) for x in engine.s['time_windows']]
 for v,t in target.items():tw[v-1][0]=max(tw[v-1][0],10+t/60)
 if hasattr(engine,'_flat_times'):del engine._flat_times
 class SameField(orig.LognormalTravelField):
  def draw(self,nominal,departure,source,goal,vehicle,trip,index):
   return super().draw(nominal,departure,source,goal,ids[vehicle],ids[trip],index)
 Online=mod['OnlineBase'];sim=Online.__new__(Online)
 sim.limit=1500;sim.counts=[];sim.memo={};sim.choices=[];sim.reserve=r
 sim.__init__(engine,rel,rs,{'B1':'locked','B2':'insertion','B3':'resequence'}[arm],
       minimum_orders=4,turnaround=5.,answer_deadlines=dead,admission='hold_50',
       plan_pool_size=1,scheduling='earliest',traffic_field=SameField(26121100+i,j,.2,.5,30.),
       commitment_diagnostics=True,wait_for_initial_pickup=True,initial_times=cal)
 # Guard and score all bookings against their common baseline. Never relax the clock after transfer.
 actual={}
 for v,t in target.items():
  a=actual[v]=sim.service_promises[v]['pickup_start']
  assert t-.00001<=a<=min(w[v,1],t+5)+.00601
  sim.service_promises[v]['pickup_start']=t
 sim._active_options=accelerate(sim)
 log=sim.run()
 au=orig.audit_dynamic_log(engine,rel,log,len(rs),minimum_orders=4,turnaround=5.,answer_deadlines=dead,allow_realized_time_violations=True)
 assert len(au['delivered'])==len(sim.service_promises)
 x=json.loads(json.dumps(dict(i=i,rep=j,arm=arm,cv=.2,reserve=r,lead=0,limit=1500,counts=sim.counts,choices=sim.choices,log=log,promises=sim.service_promises)))
 def data(i,base):return d,h,m,w,p,f,real,target,{l:dep[k] for l,k in enumerate(ids)},rs
 def shock(seed,rep,cv,t,u,v,k,b,count):return ck.timefactor(seed,rep,cv,t,u,v,ids[k],ids[b],count)
 verify=types.FunctionType(ck.verify.__code__,dict(vars(ck),inputs=data,timefactor=shock))
 row,rides=verify(x)
 row.update(supply='less',base_n=len(tar),unserved=len(drop))
 return row,x
def work(i):
 start=time.monotonic();rows=[]
 for j in range(30):
  with gzip.open(n/'raw'/f'{i:03}_{j:02}.json.gz') as fp:
   archive={(a[0]['arm'],a[0]['reserve']):a[0] for a in json.load(fp) if a[0]['lead']==0}
  for arm,r in [('B1',0),('B2',10),('B3',20)]:
   now=mod['trial'](i,j,arm,r,0)
   item=mod['record'](now,0)[0]
   assert item['run_hash']==archive[arm,r]['run_hash']
   less,x=reduced(i,j,arm,r)
   full={k:item[k] for k in less if k in item}
   full.update(supply='full',base_n=item['pax'],unserved=0)
   assert set(full)==set(less) and full['demand']==less['demand']
   rows.extend([full,less])
   if j==0:
    with gzip.open(g/'sample'/f'{i:03}_{arm}.json.gz','wt') as fp:json.dump(x,fp,separators=(',',':'))
 print(i,len(rows),round(time.monotonic()-start,2),flush=True)
 return rows
if __name__=='__main__':
 (g/'sample').mkdir(exist_ok=True)
 if 'test' in sys.argv:
  for i in [6,17,118]:
   for arm,r in [('B1',0),('B2',10),('B3',20)]:print(i,arm,reduced(i,0,arm,r)[0]['paxok'])
 else:
  t=time.monotonic()
  with Pool(4) as pool: groups=pool.map(work,sorted(plans),chunksize=1)
  with gzip.open(g/'runs.csv.gz','wt') as fp:
   out=csv.DictWriter(fp,fieldnames=list(groups[0][0]));out.writeheader()
   for rows in groups:out.writerows(rows)
  print('done',sum(map(len,groups)),time.monotonic()-t)
