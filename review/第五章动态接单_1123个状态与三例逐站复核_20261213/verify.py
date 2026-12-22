"""Independent reconstruction from normalized state, constant-speed arcs and service logs."""
from pathlib import Path
import json,csv,sys,gzip,itertools,collections,math
here=Path(__file__).resolve().parent
if not __debug__:raise ValueError('Enable assertions')
def read(name):return json.loads(gzip.decompress((here/(name+'.gz')).read_bytes()))
data=read('cases');env=data['env'];logs=read('logs')
eps=.0060001
def equal(x,y):assert abs(x-y)<1e-6,(x,y)
def evaluate(e,s,q,minimum=4):
 u=s['node'];clock=s['ready_time'];d=e['distance'];km=0
 live={a['order']:a['pickup_finish']for a in s['onboard']}
 done=set(s['completed']);p=round(s['passenger_load']*15);c=round(s['cargo_load']*20)
 trace=[]
 for v in q:
  j=(v-1)%50+1;dt=d[u][v]*2.4
  arr=clock+dt;km+=d[u][v];lo,hi=[60*(t-10)for t in e['time_windows'][v-1]]
  st=max(arr,lo);passenger=bool(e['node_type'][v-1]);ride=limit=None
  if v<=50:
   if j in live or j in done:return None,('duplicate',j)
   if st>hi+eps:return None,('pickup',j)
   live[j]=st+3
  else:
   if j not in live:return None,('precedence',j)
   f=live.pop(j);done.add(j)
   if passenger:
    ride=st-f;limit=min(70,d[j][v]*2.4+30)
    if ride>limit+eps:return None,('ride',j)
  p+=round(e['demand_passenger'][v-1]*15);c+=round(e['demand_cargo'][v-1]*20)
  if not (0<=p<=15 and 0<=c<=20 and len(live)<=6):return None,('load',j)
  label=('上车'if passenger else '取货') if v<=50 else ('下车' if passenger else '送货')
  trace.append(dict(node=v,action=label+str(j),arr=arr,start=st,finish=st+3,pax=p,cargo=c,late=hi,ride=ride,limit=limit))
  clock=st+3;u=v
 if live or len(done)<minimum or not set(s['required'])<=done:return None,('missing',0)
 ret=clock+d[u][0]*2.4
 if ret>min(360,s['trip_departure']+180)+eps:return None,('return',0)
 assert c==p==0
 return dict(ret=ret,km=km+d[u][0],trace=trace),None
def keys(seq):return ' '.join(map(str,seq))
def extend(q,x):
 for i in range(len(q)+1):
  for j in range(i,len(q)+1):yield q[:i]+(x,)+q[i:j]+(x+50,)+q[j:]
def valid_perms(todo,seq=()):
 if not todo:yield seq
 for v in todo:
  if v<=50 or v-50 not in todo:yield from valid_perms(todo-{v},seq+(v,))
def rank(c):
 return sorted(c,key=lambda q:(c[q]['ret'],c[q]['km'],q))
def candidates(e,s,orig,x):
 plain={};moves={};fail={}
 for q in extend(orig,x):
  y,err=evaluate(e,s,q)
  if y:plain[q]=y
  else:fail[q]=err
 for u in orig:
  if u>50 or u+50 not in orig:continue
  r=tuple(v for v in orig if v not in (u,u+50))
  partial=dict(s,required=set(s['required'])-{u})
  for t in extend(r,x):
   if evaluate(e,partial,t,1)[0] is None:continue
   for q in extend(t,u):
    y,_=evaluate(e,s,q)
    if y:moves[q]=y
 return plain,{**plain,**moves},fail
def exact(e,s,seq,x):
 allq={}
 for q in valid_perms(set(seq)|{x,x+50}):
  y,err=evaluate(e,s,q)
  if y:allq[q]=y
 return allq
def save(path,rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main(out):
 out.mkdir(exist_ok=False)
 expected=read('expected')
 assert len(data['states'])==len(expected)==1123
 counts=[];focus=[];traces=[];fails=[];choices=[];changes=[]
 for r,k in zip(data['states'],expected):
  i,v,s,x,idx=[r[j]for j in ['instance','vehicle','state','new_order','snapshot']]
  e=env[i];plan=tuple(s['primary_flexible'])
  p,b,f=candidates(e,s,plan,x);a=exact(e,s,plan,x)
  assert len(a)==r['enumeration']['exact_feasible_options']
  assert all(rank(g)==list(map(tuple,arch)) for g,arch in zip([p,b,a],k)),(i,idx)
  assert p.keys()<=b.keys()<=a.keys()
  meta=dict(scene=i,snapshot=idx,vehicle=v,order=x)
  counts.append(dict(**meta,time=r['time'],trip=r['trip'],d1=len(p),d2=len(b),exact=len(a)))
  opts=[candidates(e,s,tuple(t),x)for t in s['alternatives']]
  multi1={**p,**{q:y for g in opts for q,y in g[0].items()}};multi2={**b,**{q:y for g in opts for q,y in g[1].items()}}
  assert len(multi1)==r['d1']['unique_options'] and len(multi2)==r['d2']['unique_options']
  assert p.keys()<=multi1.keys()<=multi2.keys()<=a.keys() and b.keys()<=multi2.keys()
  counts[-1].update(pool1=len(multi1),pool2=len(multi2))
  if not b or p:continue
  log=logs[i]['log']
  accept,=[l for l in log if l['event']=='accept' and l.get('order')==x]
  equal(accept['time'],r['time'])
  selected=accept['vehicle']
  execution=[l for l in log if l.get('vehicle')==selected and l.get('trip')==accept['trip']]
  finish,=[l['time'] for l in execution if l['event']=='service' and l['node']==x+50]
  assert finish<360+eps
  changes.append(dict(**meta,pool_d1=len(multi1),pool_d2=len(multi2),assigned=selected,own=int(v==selected),finished=finish))
  if (i,idx)not in [(0,140),(4,131),(1,430)]:continue
  base,_=evaluate(e,s,plan)
  print(meta,'release/decision',r['release'],r['time'],'held',s['node'],s['ready_time'],'fail',collections.Counter(f.values()),'multi',len(multi1),len(multi2))
  for q,(reason,j)in f.items():fails.append(dict(**meta,nodes=keys(q),reason=reason,first_order=j))
  actual=[l for l in log if l.get('vehicle')==v and l.get('trip')==r['trip']]
  prefix=[l for l in actual if l['event']=='service' and l['time']<=s['ready_time']+1e-7]
  assert prefix[-1]['node']==s['node']
  equal(prefix[-1]['time'],s['ready_time'])
  later=[l for l in actual if l['event']=='service' and l['time']>s['ready_time']+1e-7]
  executed=tuple(l['node']for l in later);final,err=evaluate(e,s,executed)
  assert not err,err
  for l,y in zip(later,final['trace']):
   for attr,key in [('start','start'),('arrival','arr'),('finish','finish')]:equal(l[attr],y[key])
  equal(final['ret'],next(l['time'] for l in actual if l['event']=='return'))
  for label,seq,y in [('base',plan,base),('d2',rank(b)[0],b[rank(b)[0]]),('pool',rank(multi2)[0],multi2[rank(multi2)[0]]),('exact',rank(a)[0],a[rank(a)[0]]),('executed',executed,final)]:
   print(label,keys(seq),round(y['ret'],4),[(t['action'],round(t['start'],3),round(t['ride'] or 0,3))for t in y['trace']])
   for st in y['trace']:traces.append(dict(**meta,kind=label,ret=y['ret'],**st))
  for j,q in enumerate(rank(b)):
   y=b[q]
   rides={u['node']-50:u['ride'] for u in y['trace'] if u['ride'] is not None}
   choices.append(dict(**meta,rank=j+1,seq=keys(q),ret=y['ret'],km=y['km'],rides=json.dumps(rides)))
   if i!=1:print(j+1,q,round(y['ret'],5),rides)
 assert len(set((r['scene'],r['order'])for r in changes))==len(changes)==10
 for key in ['d1','d2','pool1','pool2','exact']:print(key,sum(r[key]>0 for r in counts))
 print('pool_extra',[(r['scene'],r['snapshot'])for r in counts if r['pool2'] and not r['d2']])
 print('new',len(changes),'pool-covered',sum(bool(r['pool_d1'])for r in changes),'assigned',sum(r['own']for r in changes))
 for fn,lst in [('states',counts),('changes',changes),('stops',traces),('failures',fails),('choices',choices)]:save(out/(fn+'.csv'),lst)
if __name__=='__main__':main(Path(sys.argv[1]))
