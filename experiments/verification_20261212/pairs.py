import pandas as pd
import numpy as np
import json,itertools
from pathlib import Path
out=Path(__file__).resolve().parent
root=out.parent
rows=[]
for i in range(32):
 d=json.loads((root/'ch5_20261210'/f'fixed{i}.json').read_text())
 def how(k):
    events=d['results'][k]['log']
    served={e['node']-50 for e in events if e['event']=='service' and e['node']>50 and e['finish']<=360.0000001}
    return {e['order']:('active' if 'plan_pool' in e else 'depot') for e in events if e['event']=='accept' and e['order'] in served}
 arms=list(map(how,['D0','D1-SP','D2-SP']))
 for order,time in d['rel'].items():
    if time>0:
        v=int(order);rows.append([i,v,d['types'][v-1],*[a.get(v,'unserved') for a in arms]])
x=pd.DataFrame(rows,columns='scene order passenger locked insertion resequence'.split())
assert len(x)==800
x.to_csv(out/'transitions.csv',index=False)
print(pd.crosstab(x.locked,x.insertion))
print(pd.crosstab(x.insertion,x.resequence))
print(pd.crosstab(x[x.passenger==0].locked,x[x.passenger==0].insertion))
read=lambda f:pd.read_csv(root/f)
b=read('ch6_20261211/paired.csv').query('cv==0.2').set_index(['scene','rep']).sort_index()
data={'P':np.zeros((960,4))}
for k,v in read('ch6_20261211/margins.csv').groupby('margin'):
 v=v.set_index(['scene','rep']).sort_index();assert b.index.equals(v.index)
 data['M'+str(int(k))]=np.c_[v.freight,v.extra_km,v.overtime-b.ref_overtime,v.late_freight]
for lab,folder in [('T','revision_20261211'),('A','ch7_20261211')]:
 for alpha,v in read(folder+'/alpha.csv').groupby('alpha'):
    if alpha==0:continue
    v=v.set_index(['scene','rep']).sort_index();assert b.index.equals(v.index)
    data[lab+str(round(alpha*100))]=np.c_[v.cargo,v.km-b.ref_km,v.long-b.ref_overtime,v.late_freight]
prices=read('thesis_final_20261212/prices.csv')
for params,group in prices.groupby(['price','kmCost','overtimeCost','lateCost']):
 vals=pd.DataFrame({k:v@(np.array(params)*[1,-1,-1,-1]) for k,v in data.items()},index=b.index)
 expected=group.set_index('plan').loc[vals.columns]
 assert np.allclose(vals.mean(),expected['mean']) and np.allclose((vals< -1e-6).mean(),expected.loss)
 if params==(8,1,13.4,0):
    m=vals.groupby(level=0).mean()
    choices=(m.sum()-m).idxmax(axis=1)
    m['held_choice']=choices
    m['held_value']=[m.loc[i,key] for i,key in choices.items()]
    print(choices.value_counts(),m.held_value.mean(),(m.held_value<0).sum(),(m.held_value==0).sum())
    m.to_csv(out/'heldout.csv')
print(len(prices))
