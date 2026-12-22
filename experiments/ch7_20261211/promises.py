import json,csv
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
rows=[]
for line in (here.parents[1]/'thesis_research_20261107/dynamic_stochastic_confirmation_b10_h_v1/rows.jsonl').open():
 r=json.loads(line);ps={}
 for e in r['commitment_trace']:
  if e['event']=='promise_created':
   assert not ps.keys() & e['promises'].keys()
   ps.update(e['promises'])
  if e['event']=='service_realized' and e['node']>50:
   t=ps[str(e['order'])]['delivery_arrival']
   assert abs(t-e['promised'])<1e-6 and abs(e['decomposition_error'])<1e-6
   rows.append([r['instance'],r['traffic_replication'],e['order'],t,e['planned_at_departure'],e['actual']])
with (here/'promise.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['case','rep','order','first','leg_departure_forecast','actual']);w.writerows(rows)
a=np.array(rows);b=a[a[:,5]-a[:,3]>10.006];print(a.shape,b.shape,(b[:,4]-b[:,3]>10.006).sum(),b[0])
