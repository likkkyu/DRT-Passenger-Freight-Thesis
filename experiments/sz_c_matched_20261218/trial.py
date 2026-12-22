"""Local prospective controlled comparison; only passenger IDs used to construct routes."""
from pathlib import Path
import hashlib,sys,json,time,random,math,gzip
from multiprocessing import Pool
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'sz_no_lns_20261218'))
sys.path.insert(0,str(D.parent/'sz_confirm_20261218'))
import stage1
import state_mcvrptw_v2 as decode_state
assert Path(decode_state.__file__).resolve()==D.parents[1]/'state_mcvrptw_v2.py'
from run_zero import stage1 as a,stage2 as b,replan,verify_sources
assert a.c is b.c
w=b.w
dev='formal' not in sys.argv
def initialize():
 global weights
 b.dev=dev
 b.init()
 if not dev:
  s=a.torch.load(D/'sample.pt',weights_only=True,map_location='cpu')
  assert s['seed']==2026121823 and len(s['data'])==96
  a.c.pool.extend(s['data']);w.ind.samples.extend(s['data'])
  assert len(a.c.pool)==len(w.ind.samples)==448
  assert len({tuple(x['road_node_ids'].tolist()) for x in a.c.pool})==448
 for k,v in a.c.p['config'].items():
  if hasattr(a.Config,k):assert getattr(a.Config,k)==v
 assert a.Config.MIN_ORDERS_PER_DISPATCH==4
 weights=a.models()
 for row in a.lock['models']:
  k=str(row['initial_model_seed'])
  ck=a.torch.load(a.E.parent/row['checkpoint'],weights_only=False,map_location='cpu')
  a.torch.manual_seed(int(k))
  r=a.build_model(ck);r.eval();r.set_decode_type("greedy")
  assert any(not a.torch.equal(p,q) for p,q in zip(r.parameters(),weights[k].parameters()))
  weights['R'+k]=r
 assert set(weights)=={'1234','4321','8765','R1234','R4321','R8765'}
def complete(raw,target,K,data):
 d,m,h,z=data
 def score(r):
  if not r:return 0.,0.
  live={};u=0;t=dep=max(0,z[r[0],0]-m[0,r[0]]);v=km=0.
  for j in r:
   km+=d[u,j];t=max(t+m[u,j],z[j,0]);u=j
   if j<=50:
    live[j]=t+3
    v+=max(0,t-z[j,1]-.006)+5*max(0,len(live)-6)
   else:v+=max(0,t-live.pop(j-50)-z[j-50,4]-.006)
   v+=5*max(0,sum(z[l,2] for l in live)-15);t+=3
  return v+max(0,t+m[u,0]-min(360,dep+180)-.006),km+d[u,0]
 rs=[r.copy() for r in raw]
 while len(rs)>K:rs.pop(min(range(len(rs)),key=lambda l:len(rs[l])))
 rs.extend([] for _ in range(K-len(rs)))
 pending=set(target)-set(sum(rs,[]))
 while len(pending)<sum(max(0,4-len(r)//2) for r in rs):
  r=max(rs,key=len);assert len(r)>8
  j=next(v for v in reversed(r) if v<=50)
  r.remove(j);r.remove(j+50);pending.add(j)
 count=len(pending)
 for p in sorted(pending,key=lambda x:(z[x,1],x)):
  low=min(map(len,rs))<8;best=None
  for l,r in enumerate(rs):
   if low and len(r)>=8:continue
   ov,ok=score(r)
   for i in range(len(r)+1):
    for j in range(i,len(r)+1):
     t=r[:i]+[p]+r[i:j]+[p+50]+r[j:]
     v,k=score(t)
     choice=(v-ov,k-ok,l,i,j,t)
     if best is None or choice<best:best=choice
  rs[best[2]]=best[-1]
 assert len(rs)==K and min(map(len,rs))>=8
 assert sorted(sum(rs,[]))==sorted(list(target)+[v+50 for v in target])
 return rs,count
def prepare(i,k):
 sub,n,keep=a.prep(a.c.pool[i]); cfg=a.c.p['config']
 K=min(9,n//4,math.ceil(n/5));assert K>=2
 engine=a.c.RoadRouteEngine(sub,cfg,a.c.p['profile'],vehicles=9)
 if k=='I':raw=a.make_start(engine);forced=0;seq=None
 else:raw,forced,seq=a.nn(sub,n,weights[k])
 check=a.audit_routes(sub,raw,cfg,vehicles=9)
 pre=engine.cost(raw)
 assert check['valid'] and check['completed']==pre['completed'],(k,n,check,raw,pre)
 assert len(raw)<=9 and all(len(r)>=8 for r in raw)
 if seq is not None:assert forced+seq.count(2*n+1)+pre['completed']==n
 raw=[[keep[(v-1)%n]+1+50*(v>n) for v in r] for r in raw]
 if dev and not k.startswith('R'):
  archive=json.loads((a.D/f'dev/{i}.json').read_text())[k]
  assert raw==archive['raw'] and seq==archive['seq']
 data=a.c.setup({'scene':i})
 ref,count=complete(raw,[j+1 for j in keep],K,data)
 buf,bad,soft=replan(i,ref,data,24000)
 x=dict(scene=i,key=k,ref=ref,buffer=buf,raw=raw,initial=pre,after={'completed':n},passengers=n,
        K=K,placed=count,bad=bad,soft=soft,seq=seq,forced=forced,cargo=[v+1 for v in range(50) if v not in keep])
 a.audit(i,x)
 return x
def run(i):
 src=D/('dev' if dev else 'plans')/f'{i}.json'
 jobs=json.loads(src.read_text());flow=None
 folder=D/('pilot_replay' if dev else 'results')
 dst=folder/f'{i}.gz';raw=folder/f'{i}.jsonl.gz'
 assert not dst.exists() and not raw.exists()
 rows=[]
 with gzip.open(raw.with_suffix('.tmp'),'wt',compresslevel=2) as fh:
  for key,x in jobs.items():
   assert x['scene']==i and x['key']==key
   if x['bad']:continue
   rel=b.bind(x)
   if flow is None: flow=rel
   assert flow==rel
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
def work(i):
 arms=['I']+sorted(weights)
 random.Random(20261218+i).shuffle(arms)
 jobs={k:prepare(i,k) for k in arms}
 assert len({(p['K'],tuple(p['cargo'])) for p in jobs.values()})==1
 path=D/('dev' if dev else 'plans')/f'{i}.json'
 with path.open('x') as f:json.dump(jobs,f,allow_nan=False)
 return run(i)
if __name__=='__main__':
 verify_sources()
 for f in (('dev','pilot_replay') if dev else ('plans','results')):(D/f).mkdir(exist_ok=True)
 if dev:
  initialize();print('pilot',work(6),flush=True)
 else:
  assert (D/'pilot_replay/6.gz').exists()
  for line in (D/'lock.sha256').read_text().splitlines():
   h,file=line.split(maxsplit=1);assert hashlib.sha256((D/file).read_bytes()).hexdigest()==h
  tr=a.torch.load(a.c.DEFAULT_POOL.parent/'road_native_training_pool_v3_merged_n512.pt',weights_only=True,map_location="cpu")['data']
  new=a.torch.load(D/'sample.pt',weights_only=True,map_location='cpu')['data']
  ids=lambda rows:{tuple(s['road_node_ids'].tolist()) for s in rows}
  assert len(tr)==512 and not ids(new).intersection(ids(tr))
  assert not list((D/'plans').glob('*.json'))
  st=time.monotonic()
  with Pool(4,initializer=initialize) as pool:
   for j,z in enumerate(pool.imap_unordered(work,range(352,448))):
    print(j+1,96,z,round(time.monotonic()-st,1),flush=True)
