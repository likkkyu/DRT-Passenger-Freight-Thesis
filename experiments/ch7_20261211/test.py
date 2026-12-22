from pathlib import Path
import time,sys,json,csv,numpy as np
here=Path(__file__).resolve().parent;root=here.parents[1]
sys.path.insert(0,str(root/'thesis_research_20261107'))
from verify_paired_fleet import fingerprints
src=root/'thesis_research_20261107/dynamic_stochastic_epoch_formal_20261128'
samples,_=fingerprints(src/'cases.pt')
rows=[]
for i,s in enumerate(samples):
 scene=json.loads((src/f'scenario_{i:03}.json').read_text())
 for r in scene['rows']:
  accept=[v['order'] for v in r['log'] if v['event']=='accept']
  sv={v['node']:v for v in r['log'] if v['event']=='service'}
  assert sorted(accept)==sorted(k-50 for k in sv if k>50)
  for k in accept:
   pax=int(s['node_type'][k-1]);pick=sv[k];drop=sv[k+50]
   rows.append([i,r['replication'],r['label'],k,pax,int(drop['finish']<=360.000001),int(pick['start']>(float(s['time_windows'][k-1][1])-10)*60+.006),int(drop['arrival']>(float(s['time_windows'][k+49][1])-10)*60+.006),drop['start']-pick['finish']])
with open(here/'accepted.csv','w') as f:csv.writer(f).writerows(rows)
for arm in ('D1-SP','D2-SP'):
 a=np.array([r[4:] for r in rows if r[2]==arm]);print(arm,len(a),a[:,1:4].sum(0),sum(a[:,1]*(1-a[:,0])),np.percentile(a[a[:,0]==1,-1],[50,90,95,100]),sum((a[:,1]==1)&(a[:,2]==0)&(a[:,3]==0)))
