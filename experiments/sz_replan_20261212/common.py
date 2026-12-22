from pathlib import Path
import sys,random,json,math
import numpy as np
out=Path(__file__).resolve().parent;exp=out.parent
src=exp/'sz_time_20261212'
sys.path[:0]=[str(exp/'drt_energy_20261202'),str(exp.parent/'thesis_research_20261107')]
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine
from stochastic_travel import LognormalTravelField
torch.set_num_threads(1)
p=read(exp/'drt_energy_20261202/formal/protocol.json')
assert digest(DEFAULT_POOL)==p['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
aff=read(src/'affine.json');c,s=aff['full'];l,h=aff['coverage']
scenes=read(exp/'ch4_factorial_20261211/runs.json')[::4]
def setup(x):
    i=x['scene'];e=RoadRouteEngine(pool[i],p['config'],p['profile'],vehicles=9)
    d=np.array(e.distance);tt=d*(s+c/np.clip(d,l,h));old=np.array(e.travel)*60
    a=np.zeros((101,5));a[1:,:2]=(np.array(e.s['time_windows'])-10)*60
    a[1:,2]=np.rint(np.array(e.s['demand_passenger'])*15)
    a[1:,3]=np.rint(np.array(e.s['demand_cargo'])*20)
    a[1:51,4]=np.minimum(70,np.diag(old[1:51,51:])+30)
    return d,tt,old,a
if __name__=='__main__':
    with (out/'input.txt').open('w') as f:
        for x in scenes:
            print(x['scene'],len(x['ref']),file=f)
            for r in x['ref']:print(len(r),*r,file=f)
            for m in setup(x):np.savetxt(f,m,fmt='%.15g')
    print(setup(scenes[0])[-1][:7])
