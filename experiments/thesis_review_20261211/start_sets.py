import glob,json,collections
a=collections.Counter()
for f in glob.glob('thesis_research*/dynamic_stochastic_epoch_formal*/scenario_*.json'):
 s=json.load(open(f));r={(x['label'],x['replication']):x for x in s['rows']}
 for j in range(30):
  x,y=[{(e['vehicle'],e['trip'],e['order']) for e in r[k,j]['log'] if e['time']==0 and e['event']=='accept'} for k in ('D1-SP','D2-SP')]
  delta=r['D2-SP',j]['dynamic_completed']-r['D1-SP',j]['dynamic_completed']
  a['change']+=x!=y;a['id']+={z[2] for z in x}!={z[2] for z in y};a['different' if x!=y else 'same']+=delta
  if x!=y:a[s['index']]+=1
print(a)
