"""Passenger-only plans followed by freight arrival. Per-run logs retained."""
from pathlib import Path
import gzip,json,sys,time,hashlib
from multiprocessing import Pool
D=Path(__file__).resolve().parent
E=D.parent.parent
sys.path.insert(0,str(E/'wtc_fair_20261214'))
import replay as w
import common as c
import torch
dev='formal' not in sys.argv
def init():
 w.configure()
 assert w.o.samples is c.pool and w.ind.samples is not c.pool
 if not dev and len(c.pool)==128:
  for path in [E/'wtc_fair_20261214/new.pt',D/'sample.pt']:
   x=torch.load(path,map_location='cpu',weights_only=True)['data']
   c.pool.extend(x);w.ind.samples.extend(x)
 assert len(c.pool)==len(w.ind.samples)==(128 if dev else 288)
def bind(x):
 i=x['scene']
 w.o.scenes=[x]
 w.o.plans[i,'buffer']=w.ind.refs[i,'buffer']=x['buffer']
 w.p['basecase'].cache_clear();w.ind.inputs.cache_clear()
 _,_,_,_,_,_,rel,target,dep,ref=w.ind.inputs(i,'B')
 assert set(target)=={u for r in x['ref'] for u in r if u<=50}
 assert len(ref)==len(x['ref']) and min(map(len,ref))>=8
 return {v:t for v,t in rel.items() if v in x['cargo']}
def run(i):
 src=D/('dev' if dev else 'plans')/f'{i}.json'
 jobs=json.loads(src.read_text());flow=None
 folder=D/('pilot_replay' if dev else 'results')
 dst=folder/f'{i}.gz';raw=folder/f'{i}.jsonl.gz'
 assert not dst.exists() and not raw.exists()
 rows=[]
 if not dev:
  original=json.loads((D.parent/'plans'/f'{i}.json').read_text())
  archived=json.load(gzip.open(D.parent/'results'/f'{i}.gz'))
  with gzip.open(D.parent/'results'/f'{i}.jsonl.gz','rt') as fp:logs=[json.loads(z) for z in fp]
 with gzip.open(raw.with_suffix('.tmp'),'wt',compresslevel=2) as fh:
  for key,x in jobs.items():
   assert x['scene']==i and x['key']==key
   if x['bad']:continue
   rel=bind(x)
   if flow is None: flow=rel
   assert flow==rel
   if not dev and not original[key]['bad'] and x['buffer']==original[key]['buffer']:
    oldrows=[z for z in archived if z['key']==key]
    oldlogs=[z for z in logs if z[0]==key]
    assert len(oldrows)==len(oldlogs)==48
    for row,item in zip(oldrows,oldlogs):
     assert row['policy']==item[1] and row['rep']==item[2]['rep']
     rows.append(row)
     fh.write(json.dumps(item,separators=(',',':'))+'\n')
    continue
   for j in range(1 if dev else 16):
    for policy in ['B','T10','J2']:
     sim=w.trial(i,j,policy)
     if dev: assert sim==w.trial(i,j,policy,False)
     r,v=w.audit(sim)
     if policy=='B':
      base=r.copy();before=v
      assert not r['accepted'] and not r['cargo']
     assert set(v)==set(before) and all(abs(v[u][3]-before[u][3])<1.e-7 for u in v)
     assert r['trip']==len(x['buffer']) and r['demand']==len(rel)
     assert r['pax']==x['after']['completed'] and r['accepted']==len(sim['choices'])
     loss=sum(v[u][0]<before[u][0] for u in v)
     gain=sum(v[u][0]>before[u][0] for u in v)
     assert loss-gain==base['paxok']-r['paxok']
     assert min(z[1] for z in v.values())>=-0.00001
     dh=(r['duration']-base['duration'])/60
     km=r['km']-base['km']
     cash=8*r['cargo']-km-13.4*(r['overtime']-base['overtime'])
     # A shared leg means that both order types were on board during an actual move.
     board=[set() for _ in x['buffer']];shared=set()
     for z in sim['log']:
      if z['event']=='service':
       u=z['node'];live=board[z['vehicle']]
       if u<=50:live.add(u)
       else:live.remove(u-50)
      if z['event']=='leg_start':
       live=board[z['vehicle']]
       if live.intersection(v):shared.update(live.intersection(rel))
     assert not any(board) and len(shared)<=r['accepted']
     r.update(key=key,policy=policy,requested=x['passengers'],pax_details=v,loss=loss,gain=gain,net=loss-gain,
              shared=len(shared),money=cash,money10=cash-10*dh,extra_hours=dh,extra_km=km,
              above10=sum(z[1]>10.006 for z in v.values()),ride10=sum(v[u][2]>before[u][2]+10 for u in v))
     rows.append(r)
     fh.write(json.dumps([key,policy,sim],allow_nan=False,separators=(',',':'))+'\n')
 with gzip.open(dst.with_suffix('.tmp'),'wt',compresslevel=2) as f:
  json.dump(rows,f,allow_nan=False,default=lambda z:z.item())
 raw.with_suffix('.tmp').rename(raw);dst.with_suffix('.tmp').rename(dst)
 return i,len(rows)
if __name__=='__main__':
 init()
 if dev:
  for i in [6,12,13]:print(run(i),flush=True)
 else:
  assert len(list((D/'plans').glob('*.json')))==64
  t=time.monotonic()
  with Pool(4,initializer=init) as pool:
   for j,z in enumerate(pool.imap_unordered(run,range(224,288))):print(j+1,64,z,round(time.monotonic()-t,1),flush=True)
