"""Offline passenger/freight accounting from archived Chapter 5 event logs."""
from pathlib import Path
import numpy as np,pandas as pd,torch,json,hashlib
from collections import defaultdict
h=Path(__file__).resolve().parent;e=h.parent
src=e.parent/'thesis_research_20261107/dynamic_equal_epoch_budget_20261127/cases.pt'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='8e71ce1b8b5eb18e6485a546d3c1ec2bf51c0cd7d567e0f0b71b989c7045ddc4'
samples=torch.load(src,map_location='cpu',weights_only=True)['data']
orders=[];trips=[];units=[];eps=.006
def eq(x,y):assert abs(x-y)<1e-6,(x,y)
def calculate(run):
 log=run['log'];a={};r={};s={};seq=defaultdict(list);legs=defaultdict(list);start={};end={};op={};veh={}
 for ev in log:
  typ=ev['event'];j=ev.get('trip');k=ev.get('vehicle');t=ev['time']
  if typ=='accept':
   v=ev['order'];assert v not in a;a[v]=ev
  elif typ=='trip_start':
   assert j not in start;start[j]=t;veh[j]=k
  elif typ=='return':
   assert veh[j]==k;end[j]=t
  elif typ=='service':
   v=ev['node'];assert v not in s and veh[j]==k and a[1+(v-1)%50]['trip']==j
   s[v]=ev;seq[j].append(v)
  elif typ in ['leg_start','return_leg_start']:legs[j].append(ev)
 assert start.keys()==end.keys()==seq.keys() and len(a)==run['completed'] and len(start)==run['trips']
 assert set(s)==set(a)|{u+50 for u in a}
 empty=0.;counts=defaultdict(int);tot=defaultdict(float)
 for j,z in seq.items():
  k=veh[j];s0=start[j];t=s0;u=0;goods=set();passengers=set();common=set();dist=np.zeros(4)
  counts[k]+=1
  if s0==0:assert sorted(v for v in z if v<=50 and 'plan_pool' not in a[v])==sorted(v for v in first[k] if v<=50)
  assert len(legs[j])==len(z)+1
  for v,l in zip(z+[0],legs[j]):
   assert l['source']==u and l.get('target',0)==v
   eq(t,l['time']);d=km[u,v];ar=t+2.4*d
   eq(ar,l['arrival'] if v else l['returned'])
   c=int(bool(passengers))+2*int(bool(goods));dist[c]+=d
   if c==3 and d>0:common.update(goods)
   if v==0:assert not passengers and not goods;eq(ar,end[j]);break
   ts=max(ar,win[v,0]);eq(ts,s[v]['start']);t=ts+3;eq(t,s[v]['finish'])
   b=(v-1)%50+1;active=passengers if pax[b] else goods
   if v<=50:active.add(v);assert ts<=win[v,1]+eps+1e-8
   else:active.remove(b)
   assert len(goods)+len(passengers)<=6 and sum(P[x] for x in passengers)<=15 and sum(F[x] for x in goods)<=20
   u=v
  taken=[b for b in z if b<=50];isP=any(pax[b] for b in taken);isF=any(not pax[b] for b in taken)
  depot=[b for b in taken if 'plan_pool' not in a[b]]
  assert len(depot)>=4 and all(a[b]['time']<=s0+1e-7 for b in depot) and end[j]-s0<=180.006 and end[j]<=360.006
  openP=any(pax[b] for b in depot)
  empty+=dist[0]
  trips.append([i,rep,arm,j,k,s0,end[j],int(isP),int(isF),int(openP),len(depot),len(taken),len(common),*dist])
  for b in taken:
   f=a[b];g=s[b];b2=s[b+50];assert b2['finish']<=360+1e-7 and f['vehicle']==k and rel[b]<=f['time']+1.e-7
   ride=b2['start']-g['finish'];late=int(b2['arrival']>win[b+50,1]+eps);active=int('plan_pool' in f)
   if pax[b]:assert ride<=min(70,km[b,b+50]*2.4+30)+eps+1e-7
   mode='pax' if pax[b] else 'joint' if b in common else 'separate' if isP else 'freight'
   ps=rs=np.nan
   if rep:
    pr=run['promises'][str(b)];ps=pr['pickup_start'];rs=max(win[b+50,0],pr['delivery_arrival'])-ps-3
    if pax[b]:eq(g['start']-ps,run['shifts'][str(b)])
   orders.append([i,rep,arm,j,k,b,int(rel[b]>0),active,int(openP),int(s0==0),mode,late,ps,g['start'],rs,ride,b2['finish']])
   if rel[b]>0 and not pax[b]:
    for name in [mode,'cargo','late' if late else 'timely',('via' if active else 'depot')+mode,'openedP' if openP else 'openedF','start0' if s0==0 else 'later','via' if active else 'depot']:
     tot[name]+=1
    if active and openP:tot['viaP']+=1
  for name,num in zip(['empty','pkm','fkm','mixed'],dist):tot[name]+=num
  tot['km']+=sum(dist);tot['mins']+=end[j]-s0;tot['pureF']+=not isP;tot['pureP']+=not isF;tot['both']+=isP and isF;tot['opening']+=s0==0
 for k in counts:
  js=sorted([j for j in start if veh[j]==k],key=start.get)
  assert all(end[x]+5<=start[y]+1e-7 for x,y in zip(js,js[1:]))
 eq(empty,run['empty_km'])
 units.append(dict(scene=i,rep=rep,arm=arm,n=len(start),used=len(counts),reuse=len(start)-len(counts),**tot))
for i,raw in enumerate(samples):
 def arr(name):return raw[name].double().numpy()
 points=np.vstack([arr('depot'),arr('loc')]);km=np.linalg.norm(points[:,None]-points[None,:],axis=-1)*10
 P=np.r_[0,np.rint(arr('demand_passenger')*15)];F=np.r_[0,np.rint(arr('demand_cargo')*20)]
 win=np.vstack([[10,16],arr('time_windows')])*60-600
 pax=P>0
 for rep in range(6):
  path=e/'ch5_20261210'/f'fixed{i}.json' if not rep else e/'ch5_stability_20261211'/f'synthetic_{i}_{rep-1}.json'
  data=json.loads(path.read_text());assert data['types']==list(pax[1:51])
  if not rep:first=data['initial'];rel={int(k):v for k,v in data['rel'].items()}
  assert first==data['initial'] and rel=={int(k):v for k,v in data['rel'].items()}
  for arm,run in data['results'].items():calculate(run)
o=pd.DataFrame(orders,columns='scene rep arm trip veh order dyn active startP opening mode late firstpick pickup firstride ride finish'.split())
z=pd.DataFrame(trips,columns='scene rep arm trip veh start end isP isF startP initial completed joint empty pkm fkm mixed'.split())
u=pd.DataFrame(units).fillna(0)
assert len(u)==736
for df,name in [(o,'orders'),(z,'trips'),(u,'runs')]:df.to_csv(h/(name+'.csv'),index=False,float_format='%.10f')
print(u.query('rep==0').groupby('arm').sum().round(3).T)
print(u.query('rep>0').groupby(['arm','rep']).sum()[['n','pureF','cargo','joint','separate','freight','via','viaP','viajoint','timely','km','mixed']].round(1).to_string())
print(len(o),len(z))
