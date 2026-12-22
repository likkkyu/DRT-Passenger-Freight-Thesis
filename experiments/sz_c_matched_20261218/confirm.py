"""Second computation of paired endpoint by directly counting archived passenger outcomes and freight."""
import json,sys,gzip
from pathlib import Path
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
out=[]; valid=0
for i in range(352,448):
 s=json.loads((D/f'plans/{i}.json').read_text())
 rows=json.load(gzip.open(D/f'results/{i}.gz'))
 if any(p['bad'] for p in s.values()):continue
 valid+=1
 for j in range(16):
  u={q['key']:q for q in rows if q['policy']=='J2' and q['rep']==j}
  for key,r in u.items():
   assert sum(z[0] for z in r['pax_details'].values())==r['paxok']
   out.append([i,j,'I' if key=='I' else ('R' if key.startswith('R') else 'D'), r['both'],r['paxok']/r['pax']*100,r['loss']*100])
t=pd.DataFrame(out,columns=['scene','rep','group','both','passrate','loss100'])
z=t.groupby(['scene','group'])[['both','passrate','loss100']].mean().unstack()
c=pd.read_csv(D/'contrasts.csv')
for contrast in ['I','R']:
 for metric in ['both','passrate','loss100']:
  x=z[metric].D-z[metric][contrast]
  q=c[(c.contrast=='D-'+contrast)&(c.metric==metric)&(c.scope=='common7')&(c.policy=='J2')].iloc[0]
  assert int(q.n)==valid
  ix=np.random.default_rng(26121823).integers(valid,size=(20000,valid))
  low,high=np.percentile(x.values[ix].mean(axis=1),[2.5,97.5])
  assert np.allclose([q['diff'],q.lo,q.hi],[x.mean(),low,high],atol=1.e-7,rtol=1.e-7)
  print(metric,'D minus',contrast,'confirmed')
