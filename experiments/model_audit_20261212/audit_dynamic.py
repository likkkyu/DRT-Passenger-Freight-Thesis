from audit_static import *
import random, math
from collections import defaultdict
@lru_cache(maxsize=180000)
def normal(key):
 h=hashlib.sha256(('['+','.join('"'+x+'"' if type(x)==str else str(x) for x in key)+']').encode()).digest()
 a,b=[(int.from_bytes(h[j:j+8],'big')+.5)/2**64 for j in (0,8)]
 return math.cos(math.tau*b)*math.sqrt(-2*math.log(a))
def timefactor(seed,j,c,t,u,v,k,f,z):
 if not c:return 1.
 b=math.floor(t/30);s=math.log1p(c*c)
 return math.exp((normal((seed,j,'block',b))+normal((seed,j,'leg',b,u,v,k,f,z)))*math.sqrt(s/2)-s/2)
def near(x,y):assert abs(x-y)<1e-6,(x,y)
def flow(a,seed):
 _,_,w,p,f=a;r=random.Random(seed+7731);pre=set()
 for isP in (1,0):
  g=[i for i in range(1,51) if bool(p[i])==isP];r.shuffle(g);pre.update(g[:round(len(g)*.5)])
 rel={};dead={}
 for i in range(1,51):
  u=min(150,w[i,1]-.001);v=min(u,60);q=r.random()
  rel[i]=0 if i in pre else max(.001,w[i,1]-(v+q*(u-v)))
  dead[i]=min(w[i,1],rel[i]+45)
 return rel,dead
def audit(a,rel,dead,seed,rep,cv,arm,row,init,counted_mode=False,budget=.05):
 d,m,w,p,f=a
 assert row['cap']==5 and row['minimum']==4 and row['budget_seconds']==(None if counted_mode else budget)
 ev=row['log'];R=set();A={};N=set();B={};trips={};services={};prom=row.get('promises');last=-1;ctr=Counter();idle=defaultdict(float);moving={};legs=Counter()
 rate='accepted closed joint pax cargo dyn dynF dynOK allOK cargoDone over5 over10 ride pickup paxDrop trip long late km mins active activeF afterClose epochs over50 maxms'.split()
 out={k:0 for k in rate};out.update(strict5=0,closegap=0,activeDyn=0,protectedLoss=0,events=len(ev),legCount=0)
 for seq,e in enumerate(ev):
  t=e['time'];typ=e['event'];v=e.get('order');k=e.get('vehicle');j=e.get('trip')
  assert e['sequence']==seq and t+1e-6>=last,(seq,t,last);last=t
  if k is not None:assert 0<=k<5
  if typ=='release':
   assert v not in R;R.add(v);near(t,rel[v])
  elif typ in ['accept','reject']:
   assert v in R and v not in A and v not in N and t<=dead[v]+1e-6
   if typ=='reject':near(t,dead[v]);N.add(v);continue
   active='plan_pool'in e
   if active:
    assert t+1e-6>=(rel[v]+dead[v])/2 and arm!='D0'
    out['active']+=1;out['activeF']+=int(not p[v])
   else:B.setdefault((k,j),[]).append(v)
   if prom:
    o=prom[str(v)];near(o['accept_time'],t);assert o['trip']==j and o['vehicle']==k
   A[v]=(k,j,active)
  elif typ=='trip_start':
   assert k not in moving and t+1e-6>=idle[k] and j not in trips and len(B[k,j])>=4
   if t<1e-7 and init is not None:assert sorted(B[k,j])==sorted(v for v in init[k] if v<=50)
   trips[j]=[t,0,t,{},0.,0.,[],0];moving[k]=j
  elif typ in ['leg_start','return_leg_start']:
   assert moving[k]==j
   z=trips[j];u=e['source'];h=e.get('target',0)
   assert z[1]==u;near(z[2],t)
   if h:
    oid=(h-1)%50+1
    assert A[oid][:2]==(k,j) and h not in services
   else:assert not z[3]
   count=e.get('traffic_traversal',z[7])
   if cv:assert count==legs[k] or count==z[7]
   eta=t+m[u,h]*timefactor(seed,rep,cv*.01,t,u,h,k,j,count)
   near(eta,e['arrival' if h else 'returned'])
   z[1]=h;z[2]=eta;z[7]+=1;legs[k]+=1
   out['km']+=d[u,h];out['legCount']+=1
  elif typ=='service':
   assert moving[k]==j
   z=trips[j];h=e['node'];assert z[1]==h and h not in services
   near(z[2],e['arrival']);start=max(w[h,0],z[2]);near(start,e['start']);near(start+3,t);near(t,e['finish'])
   z[2]=t;z[4]+=p[h];z[5]+=f[h];z[6].append(h)
   assert -.0001<=z[4]<=15.0001 and -.0001<=z[5]<=20.0001
   if h<=50:z[3][h]=t;assert len(z[3])<=6
   else:z[3].pop(h-50)
   services[h]=e
  elif typ=='return':
   assert moving.pop(k)==j;z=trips[j];near(t,z[2]);assert z[1]==0 and not z[3]
   out['trip']+=1;out['long']+=t-z[0]>180.006;out['late']+=t>360.006;out['mins']+=t-z[0];idle[k]=t+5
   if init is not None and z[0]<1e-7 and (arm.startswith('D1') or arm=='D0'):assert [h for h in z[6] if h in init[k]]==init[k]
  elif typ=='turnaround_complete':near(t,idle[k])
  else:raise ValueError(typ)
 assert not moving and len(R)==50==len(A)+len(N) and len(services)==2*len(A)
 assert len(A)==row['completed'] and len(trips)==row['trips'] and out['active']==row['active_insertions']
 out['accepted']=len(A)
 for v,(k,j,active) in A.items():
  a,b=services[v],services[v+50];dyn=rel[v]>1e-7;done=b['finish']<=360.0000001
  out['closegap']+=int(not done and b['finish']<=360.006)
  out['dyn']+=int(dyn and done);out['closed']+=done;out['afterClose']+=not done;out['activeDyn']+=int(active and dyn and done)
  late=a['start']>w[v,1]+.006;drop=b['arrival']>w[v+50,1]+.006;ok=done and not late and not drop
  if p[v]:
   ride=b['start']-a['finish']>min(70,m[v,v+50]+30)+.006;ok=ok and not ride
   out['pax']+=1;out['ride']+=int(ride);out['pickup']+=int(late);out['paxDrop']+=int(drop)
   if prom:
    delay=a['start']-prom[str(v)]['pickup_start']
    out['over5']+=delay>5.006;out['strict5']+=delay>5+1e-7;out['over10']+=delay>10.006;out['protectedLoss']+=int(ride or delay>5.006)
  else:
   out['cargo']+=1;out['cargoDone']+=done;out['allOK']+=int(ok);out['dynF']+=int(done and dyn);out['dynOK']+=int(ok and dyn)
  out['joint']+=int(ok)
 ms=[z['elapsed_seconds']*1000 for z in row['epochs']];out.update(epochs=len(ms),over50=sum(t>50 for t in ms),maxms=max(ms,default=0),truncated=sum(z['search_truncated'] for z in row['epochs']))
 assert out['dyn']==row['dynamic_completed']
 if not cv:
  assert not sum(out[k] for k in ['long','late','ride','pickup','afterClose']),out
  if arm.endswith('-5'):assert out['over5']==0
 return out
def main():
 joint=exp/'ch6_joint_20261211';revision=exp/'revision_20261211';st=exp/'ch5_stability_20261211'
 refs=pd.read_csv(joint/'runs.csv').set_index(['scene','rep','cv','arm']).to_dict('index');out=[]
 for name,n,seed in [('dynamic_equal_epoch_budget_20261127',32,27112732),('dynamic_stochastic_epoch_formal_20261128',16,28112832)]:
  root=src/name;data=load(root/'cases.pt')
  for i,sample in enumerate(data):
   a=arrays(sample);rel,dead=flow(a,seed+i);large=n==32
   x=read(root/(('synthetic' if large else 'scenario')+f'_{i:03}.json'))
   for v in rel:near(rel[v],x['releases'][str(v)]);near(dead[v],x['deadlines'][str(v)])
   init=None
   if large:
    jobs=[('fixed',0,0,exp/f'ch5_20261210/fixed{i}.json'),('guard',0,0,revision/f'synthetic_{i}_0.json')]+[('stability',j,0,st/f'synthetic_{i}_{j}.json') for j in range(5)]+[(tag,j,c,joint/f'raw/{tag}_{i}_{j}_{c}.json.gz') for j in range(30) for tag,c in [('joint',10),('joint',20),('reserve',20)]]
   else:jobs=[('paired',j,20,revision/f'scenario_{i}_{j}.json') for j in range(30)]+[('timed',y['replication'],20,y) for y in x['rows']]
   for tag,j,c,path in jobs:
    if tag=='timed':rows={path['label']:path}
    else:
     z=read(path);rows=z['results'];assert z['rel']==x['releases']
     if init is None:init=z['initial']
     assert init==z['initial']
    for arm,row in rows.items():
     try:
      o=audit(a,rel,dead,(26121100 if large else seed)+i,j,c,arm,row,init if tag!='timed' else None)
      if tag in ['stability','joint','reserve']:
       ref=refs.pop((i,j,c,arm))
       for key in ref.keys()&o.keys():near(o[key],ref[key])
     except Exception:print('ERROR',tag,i,j,c,arm);raise
     out.append(dict(tag=tag,scene=i,rep=j,cv=c,arm=arm,**o))
   print(i,len(out),flush=True)
 assert not refs
 D=pd.DataFrame(out);D.to_csv('verified_events.csv',index=False)
 print(D.groupby(['tag','cv','arm'])[['dyn','dynF','allOK','over5','strict5','ride','long','epochs','over50','truncated']].sum().to_string());print(D[['events','legCount','closegap','accepted','trip']].sum())
if __name__=='__main__':main()
