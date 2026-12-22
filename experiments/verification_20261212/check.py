from pathlib import Path
import numpy as np
import pandas as pd
import gzip,json,sys
root=Path(__file__).resolve().parent
experiments=root.parent
src=experiments.parent/'thesis_research_20261107'
sys.path.insert(0,str(src))
from run_dynamic_stochastic_epoch import fingerprints,ThresholdEngine,C,PROFILE
samples,_=fingerprints(src/'dynamic_equal_epoch_budget_20261127/cases.pt')
def read(path):
    return json.loads(path.read_text())
nested=read(root/'nested.json')
old=read(experiments/'ch4_20261210/results.json')
refs={(v['scene'],v['f']):v for v in old if v['cap']==20 and v['b']==5 and v['h']==999}
assert len(nested)==2880
for i in range(0,len(nested),3):
    a,b,c=nested[i:i+3]
    assert set(a['orders'])<=set(b['orders'])<=set(c['orders'])
    for r in (a,b,c):
        orig=refs[r['scene'],r['f']]
        if r['rep']==0 or r['f']==1:assert orig['routes']==r['routes']
        assert r['passenger_routes']==orig['passenger_routes']
df=pd.DataFrame(nested)
totals=df.groupby(['rep','f'])[['cargo','offered']].sum()
totals['rate']=totals.cargo/totals.offered
totals.to_csv(root/'intensity.csv')
print(totals.groupby('f').agg(['mean','min','max']))
print('monotone',[(totals[k].unstack().diff(axis=1).iloc[:,1:]*s>0).all(axis=1).sum() for k,s in [('cargo',1),('rate',-1)]])
raw=experiments/'ch6_joint_20261211/raw'
records=[]
for i,s in enumerate(samples):
    e=ThresholdEngine(s,C,PROFILE,4,vehicles=9)
    for j in range(30):
        joint=json.load(gzip.open(raw/f'joint_{i}_{j}_20.json.gz'))
        reserve=json.load(gzip.open(raw/f'reserve_{i}_{j}_20.json.gz'))
        assert joint['initial']==reserve['initial']
        orders={v for route in joint['initial'] for v in route if v<=50 and joint['types'][v-1]==1}
        baseline={}
        for name,run in [('R0',joint['results']['D2-SP-5']),*reserve['results'].items()]:
            services={a['node']:a for a in run['log'] if a['event']=='service'}
            for v in orders:
                p=run['promises'][str(v)]
                assert p['accept_time']==0 and baseline.setdefault(v,p)==p
                start,end=services[v],services[v+50]
                shift=start['start']-p['pickup_start']
                ride=end['start']-start['finish']
                limit=min(70,60*e.distance[v][v+50]/e.c['VEHICLE_SPEED']+30)
                records.append([i,j,v,name,shift,ride,limit,shift>5.006,ride>limit+.006])
p=pd.DataFrame(records,columns='scene rep order arm delay ride limit late long'.split())
p['either']=p.late|p.long
p.to_csv(root/'opening.csv.gz',index=False)
print(p.groupby('arm')[['late','long','either']].sum(),p.groupby('arm').size())
print(p.groupby(['arm','scene','rep']).either.max().groupby(level=0).sum())
for metric in ['late','long','either']:
    vals=p.pivot(index=['scene','rep','order'],columns='arm',values=metric).astype(int)
    print(metric,'avoided/new',sum(vals.R0>vals.R5),sum(vals.R0<vals.R5))
    change=(vals.R5-vals.R0).groupby(level=[0,1]).agg(['sum','size']).to_numpy().reshape(32,30,2)
    rng=np.random.default_rng(261212)
    res=change[rng.integers(32,size=(10000,32,1)),rng.integers(30,size=(10000,32,30))].sum((1,2))
    print(100*(vals.R5-vals.R0).mean(),np.percentile(100*res[:,0]/res[:,1],[2.5,97.5]))
