"""Paired changes in accepted passengers and operating contributions at high CV.
Baseline D2-SP-5. All completed parcels are paid. No late fee.
A passenger's net contribution enters only as a sensitivity parameter.
"""
from pathlib import Path
import numpy as np
import pandas as pd
base=Path(__file__).resolve().parent
df=pd.read_csv(base.parent/'ch6_joint_20261211/runs.csv')
x=df[df.cv==20].set_index(['arm','scene','rep']).sort_index()
ref=x.loc['D2-SP-5']
assert ref.index.equals(pd.MultiIndex.from_product([range(32),range(30)]))
cols=['pax','cargoDone','km','long','allOK']
allrows=[]
for key in ['R5','R10','R20']:
    z=x.loc[key]
    assert z.index.equals(ref.index)
    assert (z.closed==z.accepted).all() and (ref.closed==ref.accepted).all()
    assert (z.closed==z.pax+z.cargoDone).all() and (ref.closed==ref.pax+ref.cargoDone).all()
    delta=z[cols]-ref[cols]
    delta['balance']=8*delta.cargoDone-delta.km-13.4*delta.long
    delta['balance_p4']=delta.balance+4*delta.pax
    delta['balance_p6']=delta.balance+6*delta.pax
    delta['balance_p8']=delta.balance+8*delta.pax
    stats=delta.mean()
    print(key,stats.to_dict(),'break_even',-stats.balance/stats.pax)
    print('negative share', (delta.balance< -1e-6).mean(),(delta.groupby(level=0).balance.mean() < -1e-6).sum())
    rng=np.random.default_rng(261212)
    i,j=rng.integers(32,size=(10000,32,1)),rng.integers(30,size=(10000,32,30))
    for k in delta:
        means=delta[k].to_numpy().reshape(32,30)[i,j].mean(axis=(1,2))
        lo,hi=np.percentile(means,[2.5,97.5])
        allrows.append([key,k,stats[k],lo,hi,(delta[k]<-1e-6).mean()])
pd.DataFrame(allrows,columns=['arm','change','mean','lo','hi','negative_share']).to_csv(base/'dynamic.csv',index=False)
