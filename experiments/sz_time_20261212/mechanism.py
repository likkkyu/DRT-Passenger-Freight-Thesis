"""Decompose the nominal moving time difference, without random draws, waiting, or stop service."""
from pathlib import Path
import json,sys,numpy as np,pandas as pd
out=Path(__file__).resolve().parent;exp=out.parent
sys.path[:0]=[str(exp/'drt_energy_20261202'),str(exp.parent/'thesis_research_20261107')]
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine
p=read(exp/'drt_energy_20261202/formal/protocol.json')
assert digest(DEFAULT_POOL)==p['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
aff=read(out/'affine.json');c,s=aff['full'];l,h=aff['coverage']
rows=[]
for scene in read(exp/'ch4_factorial_20261211/runs.json')[::4]:
    i=scene['scene'];e=RoadRouteEngine(pool[i],p['config'],p['profile'],vehicles=9)
    for lab in ['ref','routes']:
        a=np.array([e.distance[u][v] for r in scene[lab] for u,v in zip([0]+r,r+[0])])
        b=a*(s+c/np.clip(a,l,h))
        rows.append([i,lab,len(a),len(scene[lab]),int((a<l).sum()),int((a>h).sum()),int((b>a*2.4).sum()),a.sum(),2.4*a.sum(),b.sum()])
x=pd.DataFrame(rows,columns='scene plan segments trips below above longer km original linear'.split())
x.to_csv(out/'mechanism.csv',index=False)
print(x.groupby('plan').sum().T)
print(x.groupby('plan').mean().T)
print(c/(2.4-s))
