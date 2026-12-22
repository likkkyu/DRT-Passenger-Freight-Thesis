from explore import *
import numpy as np,pandas as pd
s=exp.parent/'thesis_research_20261107/dynamic_stochastic_confirmation_b10_h_v1/rows.jsonl'
out=[]
for line in open(s):
 r=json.loads(line);p={}
 leg={v['target']:v for v in r['log'] if v['event']=='leg_start'}
 for e in r['commitment_trace']:
  if e['event']=='promise_created':
   for k,first in e['promises'].items():
    assert k not in p;p[k]=first['delivery_arrival']
  elif e['event']=='service_realized' and e['node']>50:
   k=str(e['order']);t=leg[e['node']]
   assert abs(p[k]-e['promised'])<1e-6 and abs(e['actual']-t['arrival'])<1e-6
   out.append([r['instance'],r['traffic_replication'],k,p[k],t['time'],e['planned_at_departure'],e['actual']])
v=pd.DataFrame(out,columns='scene rep order first leave forecast actual'.split());assert len(v)==15224
v['flag']=v.forecast>v['first']+10.006;v['late']=v.actual>v['first']+10.006;v['lead']=v['first']+10-v.leave
print(pd.crosstab(v.flag,v.late))
for g in [v[v.flag],v[v.flag & v.late]]:
 print(len(g),sum(g.lead>0),sum(g.lead>=5),np.percentile(g.lead,[5,50,95]),g.late.mean())
v.to_csv('warning.csv.gz',index=False)
