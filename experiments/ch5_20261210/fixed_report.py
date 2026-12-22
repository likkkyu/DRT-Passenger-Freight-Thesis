from pathlib import Path
import json,numpy as np
rows=[];pairs=[];times=[[],[],[]];n=[0]*3
for i in range(32):
 d=json.loads((Path(__file__).parent/f'fixed{i}.json').read_text())
 dyn={int(k) for k,v in d['rel'].items() if v>0}
 pax={k+1 for k,v in enumerate(d['types']) if v}
 records=[];metrics=[]
 for j,label in enumerate(['D0','D1-SP','D2-SP']):
  a=d['results'][label];logs=a['log']
  accept={v['order'] for v in logs if v['event']=='accept'}
  sv={v['node']:v for v in logs if v['event']=='service'}
  assert accept=={k-50 for k in sv if k>50} and max(v['finish'] for v in sv.values())<=360.006
  records.append({k:np.array([sv[k]['start'],sv[k+50]['start']-sv[k]['finish']]) for k in accept&pax})
  metrics.append([len(accept),len(accept&pax),len(accept-pax),len(accept&dyn),len(accept&dyn&pax),len((accept&dyn)-pax),a['active_insertions'],a['trips'],a['empty_km'],a['dynamic_answer_min'],a['simulator_seconds']])
  times[j].extend(e['elapsed_seconds']*1000 for e in a['epochs'])
  n[j]+=sum(e['search_truncated'] for e in a['epochs'])
 rows.append(metrics)
 pairs.append([])
 for j in (1,2):
  x,y=records[j-1:j+1];diff=np.array([y[k]-x[k] for k in x.keys()&y.keys()])
  pairs[-1].append([len(diff),*diff.mean(0),*np.maximum(diff,0).mean(0),*(diff>.006).sum(0)])
a=np.array(rows);print('means',a.mean(0));print('sum',a.sum(0)[:,:8])
for j in range(3):print(len(times[j]),n[j],np.percentile(times[j],[95,100]),sum(v>50 for v in times[j]))
for j in (1,2):
 u=np.array(pairs)[:,j-1];z=np.column_stack((a[:,j]-a[:,j-1],u))
 ii=np.random.default_rng(261210).integers(0,32,(20000,32))
 print('pair',j,z.mean(0).round(4),u.sum(0))
 for k in [0,3,4,5,6,12,13]:
  v=z[:,k];print(k,np.percentile(v[ii].mean(1),[2.5,97.5]).round(4),sum(v>0),sum(v==0),sum(v<0))
