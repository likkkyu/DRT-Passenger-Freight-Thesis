"""Certify only Table 4-9 'both': fixed passenger assignment/order, no return extension.
Durations in minutes from 10:00. Directed shortest path closure only relaxes screening.
The final search uses the archived matrix and earliest service recurrence throughout.
"""
from pathlib import Path
import sys,json,numpy as np,hashlib,csv,itertools
here=Path(__file__).resolve().parent;exp=here.parent
sys.path.insert(0,str(exp/'model_audit_20261212'))
from audit_static import arrays,load,road
s=exp/'thesis_review_20261213'
roadfile=road
assert hashlib.sha256(road.read_bytes()).hexdigest()=='600e11131f8de7c0c3d6a356c6ff5438e59075e1955dc23884a76ab188ca7711'
pool=load(road)
src={z['scene']:z for z in json.loads((s/'joint.json').read_text()) if z['b']==z['h']==0}
plans={(z['scene'],z['lim']):z['routes'] for z in json.loads((s/'shift.json').read_text()) if z['mode']=='both'}
def base(q):
 d=max(0.,w[q[0],0]-tm[0,q[0]])
 t=d;u=0;events={}
 for v in q:
  events[v]=max(w[v,0],t+tm[u,v]);t=events[v]+3;u=v
 return d,t+tm[u,0],events
def screen(q,x):
 # If the full trip is feasible, deleting all freight except x cannot make
 # earliest arrival later under the directed closure. Bound passenger dropoff
 # by the latest allowed pickup plus the maximum allowed ride, not the new pickup.
 n=len(q);valid=[]
 for a in range(n+1):
  for b in range(a,n+1):
   t=d;u=0
   for v in q[:a]+[x]+q[a:b]+[x+50]+q[b:]:
    arrival=max(w[v,0],t+lb[u,v])
    if arrival>latest[v]+1e-8:break
    t=arrival+3;u=v
   else:
    if t+lb[u,0]<=end+1e-8:valid.append((a,b))
 return valid
def enumerate_routes(q,slots):
 options=sorted(slots)
 # Fill a particular gap only if the (pickup gap,delivery gap) pair was
 # reachable in the relaxed one-order projection.

 choices={};visits=0
 def walk(j,u,t,seq,live,goods,ok):
  nonlocal visits
  visits+=1
  if j==len(q) and not live:
   if t+tm[u,0]<=end+1e-9:
    key=tuple(sorted(goods))
    z=(int(sum(ok)),float(t+tm[u,0]),seq)
    if key not in choices or (-z[0],z[1],z[2])<(-choices[key][0],choices[key][1],choices[key][2]):choices[key]=z
  if t+lb[u,0]>end+1e-8:return
  if j<len(q) and t+lb[u,q[j]]>latest[q[j]]+1e-8:return
  # Continue even after all passengers have left, until no admissible stop remains.
  nxt=[q[j]] if j<len(q) else []
  nxt.extend(x for x in options if x not in goods and any(a==j for a,b in slots[x]))
  for x in live:
   if not f[x]:continue
   slot=sum(1 for v in seq[:seq.index(x)] if p[v])
   if not any(a==slot and b>=j for a,b in slots[x]):return
   if (slot,j) in slots[x]:nxt.append(x+50)
  for v in nxt:
   aa=t+tm[u,v];t1=max(w[v,0],aa)
   if t1>latest[v]+1e-9 or t1+3+lb[v,0]>end+1e-8:continue
   if v<=50:
    if len(live)>=6 or sum(f[i] for i in live)+f[v]>20 or sum(p[i] for i in live)+p[v]>15:continue
    lv={**live,v:t1}
   else:
    x=v-50
    if p[x] and t1-live[x]-3>maxride[x]+1e-9:continue
    lv=live.copy();lv.pop(x)
   walk(j+int(p[v]!=0),v,t1+3,seq+(v,),lv,goods|{v} if v<=50 and f[v] else goods,ok+(aa<=w[v,1]+tol,) if v>50 and f[v] else ok)
 walk(0,0,d,(),{},set(),())
 assert () in choices
 return choices,visits
if __name__=='__main__':
 out=[];diag=[];matrix=[]
 for i,x in sorted(src.items()):
  km,tm,w,p,f=arrays(pool[i]);lb=tm.copy()
  for node in range(101):lb=np.minimum(lb,lb[:,node,None]+lb[None,node,:])
  matrix.append([i,(tm-lb).max()])
  assert set(x['orders'])=={k for k in range(1,51) if f[k]}
  for tol in (.006,0.):
   for lim in (0,5):
    all_routes=[];subsets={frozenset():(0,[],0.)};candidates=set()
    for k,q in enumerate(x['passenger_routes']):
     d,ret,ts=base(q);end=min(ret,360.,d+180)+tol
     latest=np.full(101,np.inf);latest[1:51]=w[1:51,1]+tol
     maxride={}
     for v in q:
      if v<=50:
       latest[v]=min(latest[v],ts[v]+lim+tol)
       maxride[v]=min(ts[v+50]-ts[v]-3+lim,70,tm[v,v+50]+30)+tol
       latest[v+50]=latest[v]+3+maxride[v]
     keep={v:l for v in x['orders'] if (l:=screen(q,v))}
     candidates.update(keep)
     opts,calls=enumerate_routes(q,keep)
     if tol:
      greedy=plans[i,lim][k];assert tuple(sorted(v for v in greedy if v<=50 and f[v])) in opts
     diag.append([i,lim,tol,k,len(q),len(x['orders']),len(keep),sum(map(len,keep.values())),len(opts),max(map(len,opts)),calls])
     fresh={}
     for prev,(ok,routes,rr) in subsets.items():
      for goods,(timely,back,r) in opts.items():
       if not prev.isdisjoint(goods):continue
       merged=prev.union(goods);now=(ok+timely,routes+[r],rr+back)
       if merged not in fresh or (-now[0],now[2])<(-fresh[merged][0],fresh[merged][2]):fresh[merged]=now
     subsets=fresh
     all_routes.append(dict(trip=k,keep=keep,sets=[dict(goods=z,ontime=a,back=b,route=c) for z,(a,b,c) in opts.items()]))
    chosen=max(subsets,key=lambda z:(len(z),subsets[z][0],-subsets[z][2]))
    best=max(subsets,key=lambda z:(subsets[z][0],len(z),-subsets[z][2]))
    out.append(dict(scene=i,lim=lim,tol=tol,screen=len(candidates),trips=all_routes,reachable=len(subsets),max_count=len(chosen),max_ontime=subsets[best][0],ontime_at_max=subsets[chosen][0],witness=subsets[chosen][1],timely_witness=subsets[best][1]))
  print(i,'done',[(y['max_count'],y['max_ontime']) for y in out[-4:]],flush=True)
 (here/'gap.json').write_text(json.dumps(out))
 with (here/'gap.csv').open('w') as fp:
  wr=csv.writer(fp);wr.writerow('scene lim tol k nodes demand screen placements sets largest visited'.split());wr.writerows(diag)
 print('max closure correction',max(z[1] for z in matrix))
 for tol,lim in itertools.product((.006,0.),(0,5)):
  a=[z for z in out if z['tol']==tol and z['lim']==lim]
  print(tol,lim,'screen, max count, max timely, max timely at max count:',[sum(z[j] for z in a) for j in ['screen','max_count','max_ontime','ontime_at_max']])
