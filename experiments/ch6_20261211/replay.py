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
 def run(routes,cv,rep):
  field=LognormalTravelField(26121100+i,rep,cv,.5,30)
  count=late=long=ride=freight=latecargo=0;total=km=0.;upt={}
  for k,route in enumerate(routes):
   t=depart=max(0,(e.s['time_windows'][route[0]-1][0]-10-e.travel[0][route[0]])*60);prev=0;pickup={}
   for j,v in enumerate([*route,0]):
    nominal=e.travel[prev][v]*60;km+=e.distance[prev][v]
    arr=t+field.draw(nominal,t,prev,v,k,k,j).actual
    if not v:
     late+=arr>360+.006;long+=arr-depart>180+.006;break
    lo,hi=[(h-10)*60 for h in e.s['time_windows'][v-1]];start=max(arr,lo);t=start+3
    pax=e.s['node_type'][v-1]==1
    if v<=50:
     pickup[v]=t
     if pax:upt[v]=start;count+=start>hi+.006
    elif pax:ride+=start-pickup[v-50]>min(70,60*e.travel[v-50][v]+30)+.006
    else:freight+=t<=360+.006;latecargo+=arr>hi+.006
    prev=v
  return np.array([freight,km,count,ride,long,late,latecargo]),upt
 def margin(route):
  prev=0;t=depart=max(0,(e.s['time_windows'][route[0]-1][0]-10-e.travel[0][route[0]])*60)
  for v in route:
   t=max(t+60*e.travel[prev][v],(e.s['time_windows'][v-1][0]-10)*60)+3;prev=v
  end=t+60*e.travel[prev][0]
  return min(360-end,180-(end-depart))
 plans={h:[r if margin(r)>=h-.006 else a for a,r in zip(scene['ref'],scene['routes'])] for h in (5,10)}
 nominal_pickups={h:run(rs,0,0)[1] for h,rs in [(0,scene["routes"]),*plans.items()]}
 for cv in (0,.1,.2):
  for rep in range(1 if cv==0 else 30):
   a,x=run(scene['ref'],cv,rep);b,y=run(scene['routes'],cv,rep);assert set(x)==set(y)
   diff=np.array([max(0,y[j]-x[j]) for j in x])
   if cv==0:assert diff.max()<=5.006 and max(b[2:6])==0
   if cv==.2:
    for h,rs in [(0,scene['routes']),*plans.items()]:
     v,ut=(b,y) if h==0 else run(rs,cv,rep)
     guards.append([i,rep,h,len(x),len(rs),v[0],v[1]-a[1],v[2],v[3],v[4],v[5],v[6],sum(ut[j]-x[j]>5.006 for j in x),sum(ut[j]-nominal_pickups[h][j]>5.006 for j in x)])
   rows.append([i,cv,rep,len(x),len(scene['ref']),len(scene['cargo']),*a,*b,diff.mean(),sum(diff>5.006)])
with (here/'paired.csv').open('w') as f:
 w=csv.writer(f);labels='freight km pickup ride overtime late_return late_freight'.split();w.writerow(['scene','cv','rep','pax','trips','offered',*['ref_'+k for k in labels],*['mix_'+k for k in labels],'extra_wait','over5']);w.writerows(rows)
rr=np.array(rows);out={}
for cv in (0,.1,.2):
 a=rr[rr[:,1]==cv];n=len(a);d=a[:,14]-a[:,7];g=a[:,13]
 out[cv]=dict(pax=a[:,3].sum(),n=n,freight=g.mean(),dkm=d.mean(),kmprice=d.mean()/g.mean(),extra=a[:,-2].mean(),over5=a[:,-1].sum()/a[:,3].sum(),rates=[[a[:,j].sum()/a[:,k].sum() for j,k in ((o+2,3),(o+3,3),(o+4,4),(o+5,4))] for o in (6,13)],latecargo=a[:,19].mean())
(here/'summary.json').write_text(json.dumps(out,indent=2));print(out)

g=np.array(guards);np.savetxt(here/'margins.csv',g,delimiter=',',header='scene,rep,margin,pax,trips,freight,extra_km,pickup,ride,overtime,late_return,late_freight,over5,plan_over5',comments='')
for h in (0,5,10):
 a=g[g[:,2]==h];print(h,a[:,5:7].mean(0),a[:,9].sum()/a[:,4].sum(),a[:,12].sum()/a[:,3].sum(),a[:,11].mean(),a[:,9].mean())
a=g[g[:,2]==10];b=g[g[:,2]==0];rng=np.random.default_rng(261211);si=rng.integers(32,size=(10000,32,1));ri=rng.integers(30,size=(10000,32,30))
for k in (5,9):
 x=(a[:,k]-b[:,k]).reshape(32,30);print(k,x.mean(),np.percentile(x[si,ri].mean((1,2)),[2.5,97.5]))
