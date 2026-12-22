"""Hold routing and all promises at their original nominal settings. Vary execution only."""
from pathlib import Path
import sys,json,math,functools
import pandas as pd
import numpy as np
out=Path(__file__).resolve().parent;exp=out.parent
sys.path[:0]=[str(exp/'drt_energy_20261202'),str(exp.parent/'thesis_research_20261107')]
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine
from stochastic_travel import LognormalTravelField
torch.set_num_threads(1)
p=read(exp/'drt_energy_20261202/formal/protocol.json')
assert digest(DEFAULT_POOL)==p['pool'] and p['config']['VEHICLE_SPEED']==25
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
sample=pd.read_csv(out/'sample.csv').query('offset==0.1').set_index('source')
aff=read(out/'affine.json');c,s=aff['full'];l,h=aff['coverage']
conditions={'orig':(1,.2),'ratio':(sample.loc['OD','multiplier'],.2),'affine':(None,.2),'early':(None,.2),'half':(None,.2),'wide':(None,aff['residual_cv']),'segment':(sample.loc['UTC8','multiplier'],.2)}
rows=[];lengths=[]
for scene in read(exp/'ch4_factorial_20261211/runs.json')[::4]:
    i=scene['scene'];e=RoadRouteEngine(pool[i],p['config'],p['profile'],vehicles=9)
    ref,mix=scene['ref'],scene['routes']
    def run(route,k,field=None,factor=1,alpha=0):
        t=depart=max(0,(e.s['time_windows'][route[0]-1][0]-10-e.travel[0][route[0]])*60)
        prev=0;pick={};on={};risk=pickup=ride=freight=latecargo=both=pax=0;km=0.
        for j,v in enumerate([*route,0]):
            nominal=e.travel[prev][v]*60;d=e.distance[prev][v];km+=d
            if field is None:
                dt=nominal*(1+alpha)
            else:
                mean=nominal*factor if factor is not None else d*(s+c/min(h,max(l,d)))
                if tag=="early":mean=d*(aff["earlier"][1]+aff["earlier"][0]/min(h,max(l,d)))
                if tag=="half":mean=(nominal+mean)*.5
                dt=field.draw(mean,t,prev,v,k,k,j).actual
            arr=t+dt
            if not v:
                left=min(360-arr,180-(arr-depart))
                break
            lo,hi=[(q-10)*60 for q in e.s['time_windows'][v-1]]
            start=max(arr,lo);t=start+3
            isp=e.s['node_type'][v-1]==1
            if v<=50:
                pick[v]=t;on[v]=start<=hi+.006
                risk+=int(not on[v]);pickup+=int(isp and not on[v]);pax+=int(isp)
            elif isp:ride+=int(start-pick[v-50]>min(70,60*e.travel[v-50][v]+30)+.006)
            else:
                freight+=int(t<=360+.006);latecargo+=int(arr>hi+.006)
                both+=int(t<=360+.006 and on[v-50] and arr<=hi+.006)
            prev=v
        return np.array([pax,freight,both,km,pickup,ride,int(arr-depart>180+.006),int(arr>360+.006),latecargo,risk,left])
    choices={'P':[False]*len(ref),'M0':[True]*len(ref)}
    for a,b in zip(ref,mix):
        same=lambda r: [v for v in r if e.s['node_type'][v-1]==1]
        assert same(a)==same(b)
        lengths.extend(e.distance[u][v] for u,v in zip([0]+b,b+[0]))
    for m in (5,10):
        choices['M'+str(m)]=[run(r,k)[-1]>=m-.006 for k,r in enumerate(mix)]
    for m in (5,10,20):
        stress=[run(r,k,alpha=m/100) for k,r in enumerate(mix)]
        choices['T'+str(m)]=[not (r[6] or r[7]) for r in stress]
        choices['A'+str(m)]=[not (r[6] or r[7] or r[5] or r[9]) for r in stress]
    for rep in range(30):
        for tag,(factor,cv) in conditions.items():
            field=LognormalTravelField(26121100+i,rep,cv,.5,30)
            Y=[]
            for k,(a,b) in enumerate(zip(ref,mix)):
                va=run(a,k,field,factor)
                vb=va if a==b else run(b,k,field,factor)
                assert va[0]==vb[0]
                Y.append((va,vb))
            Y=np.asarray(Y)
            for name,select in choices.items():
                res=Y[np.arange(len(Y)),np.array(select,dtype=int)].sum(0)
                rows.append([tag,i,rep,name,len(Y),*res[:9]])
    print(i,end=' ',flush=True)
df=pd.DataFrame(rows,columns='case scene rep plan trips pax cargo both km pickup ride long late_return late_cargo'.split())
assert len(df)==len(conditions)*9600
keys=['case','scene','rep']
ref=df[df.plan=='P'].set_index(keys)
df=df.join(ref[['long','km']],on=keys,rsuffix='_p')
df['income']=8*df.cargo-(df.km-df.km_p)-13.4*(df.long-df.long_p)
df['loss']=df.income< -1e-6
df.to_csv(out/'runs.csv',index=False)
summary=df.groupby(['case','plan'])[['pax','trips','cargo','both','pickup','ride','long','late_return','late_cargo','income','loss']].mean()
for f in ['pickup','ride','long','late_return']:
    summary[f]*=100/summary['pax' if f in ['pickup','ride'] else 'trips']
summary.loss*=100
prices=pd.read_csv(exp/'thesis_final_20261212/prices.csv').query('price==8 and kmCost==1 and overtimeCost==13.4 and lateCost==0').set_index('plan')
oldrisk=read(exp/'thesis_final_20261212/risk.json')
for k,r in summary.loc['orig'].iterrows():
    assert np.allclose([r.income,r.loss,r.long,r.ride],[prices.loc[k,'mean'],100*prices.loc[k,'loss'],*oldrisk[k]]),k
summary.to_csv(out/'summary.csv')
print('\nlengths',len(lengths),sum(d<l for d in lengths),sum(d>h for d in lengths),np.quantile(lengths,[.05,.5,.95]))
print(summary[['cargo','both','ride','long','income','loss']].round(3).to_string())
