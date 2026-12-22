"""Paired out-of-plan road travel on frozen chapter four routes, times in minutes."""
from pathlib import Path
import sys,json,csv,math
import numpy as np
here=Path(__file__).resolve().parent;root=here.parents[1]
sys.path[:0]=[str(here.parent/'drt_energy_20261202'),str(root/'thesis_research_20261107')]
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine
from stochastic_travel import LognormalTravelField
p=read(here.parent/'drt_energy_20261202/formal/protocol.json')
assert digest(DEFAULT_POOL)==p['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
rows=[];guards=[]
for scene in read(here.parent/'ch4_factorial_20261211/runs.json')[::4]:
 i=scene['scene'];e=RoadRouteEngine(pool[i],p['config'],p['profile'],vehicles=9)
 def run(routes,cv,rep,alpha=0):
  field=LognormalTravelField(26121100+i,rep,cv,.5,30)
  count=late=long=ride=freight=latecargo=0;total=km=0.;upt={}
  for k,route in enumerate(routes):
   t=depart=max(0,(e.s['time_windows'][route[0]-1][0]-10-e.travel[0][route[0]])*60);prev=0;pickup={}
   for j,v in enumerate([*route,0]):
    nominal=e.travel[prev][v]*60;km+=e.distance[prev][v]
    arr=t+nominal*(1+alpha) if alpha else t+field.draw(nominal,t,prev,v,k,k,j).actual
    if not v:
     late+=arr>360+.006;long+=arr-depart>180+.006;break
    lo,hi=[(h-10)*60 for h in e.s['time_windows'][v-1]];start=max(arr,lo);t=start+3
    pax=e.s['node_type'][v-1]==1
    if v<=50:
     pickup[v]=t
     if pax:upt[v]=start
     count+=start>hi+.006
    elif pax:ride+=start-pickup[v-50]>min(70,60*e.travel[v-50][v]+30)+.006
    else:freight+=t<=360+.006;latecargo+=arr>hi+.006
    prev=v
  return np.array([freight,km,count,ride,long,late,latecargo]),upt

 for alpha in [0,.05,.10,.20]:
  routes=[]
  for ref,r in zip(scene['ref'],scene['routes']):
   v,_=run([r],0,0,alpha)
   routes.append(r if max(v[4:6])==0 else ref)
  if not alpha:assert routes==scene['routes']
  for rep in range(30):
   v,t=run(routes,.2,rep)
   rows.append([i,alpha,rep,len(routes),*v])
with open(here/'alpha.csv','w') as f:
 w=csv.writer(f);w.writerow('scene alpha rep trips cargo km pickup ride long late_return late_freight'.split());w.writerows(rows)
for a in (0,.05,.1,.2):
 d=np.array([x for x in rows if x[1]==a]);print(a,d[:,4].mean(),d[:,8].sum()/d[:,3].sum(),d[:,7].sum()/28740,d[:,9].sum())
