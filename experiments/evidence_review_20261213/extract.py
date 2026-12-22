from pathlib import Path
from docx import Document
import csv,gzip,json,math
g=Path(__file__).resolve().parent;e=g.parent/'dynamic_calibrated_20261212';out=g/'复算'
d=Document(next(Path('/tmp/ky_evidence13').glob('李*docx')))
z={}
for i in range(63,67):
 z[str(i-43)]={r.cells[0].text[:2]:[c.text for c in r.cells[1:]] for r in d.tables[i].rows[1:]}
(out/'published.json').write_text(json.dumps(z,ensure_ascii=False,indent=2),encoding='utf-8')
rows={}
for r in csv.DictReader((e/'runs.csv').open()):
 if float(r['cv'])!=.2: continue
 key=(int(r['scene']),int(r['rep']),r['arm'],int(r['reserve']))
 assert key not in rows
 rows[key]=r
assert len(rows)==9600
seen=set()
with gzip.open(out/'observations.csv.gz','wt',encoding='utf-8',newline='') as f:
 w=csv.writer(f)
 cols='pax trip demand cargo both either own5 km duration overtime'.split()
 w.writerow(['scene','rep','arm','reserve',*cols,'ride_minutes'])
 for file in sorted((e/'raw').glob('*_20_*.json.gz')):
  with gzip.open(file) as stream: events=json.load(stream)
  for x in events:
   key=(x['i'],x['rep'],x['arm'],x['reserve']);r=rows[key];assert key not in seen;seen.add(key)
   assert x['cv']==.2 and x['limit']==1500
   by={a['node']:a for a in x['log'] if a['event']=='service'}
   pax=[int(j) for j,v in x['promises'].items() if v['accept_time']==0]
   assert len(pax)==int(r['pax'])
   rides=[by[j+50]['start']-by[j]['finish'] for j in pax]
   assert sum(by[j]['start']-x['promises'][str(j)]['pickup_start']>5.006 for j in pax)==int(r['own5'])
   starts={a['trip']:a['time'] for a in x['log'] if a['event']=='trip_start'}
   minutes=[a['time']-starts[a['trip']] for a in x['log'] if a['event']=='return']
   assert len(minutes)==int(r['trip']) and sum(t>180.006 for t in minutes)==int(r['overtime'])
   assert math.isclose(sum(minutes),float(r['duration']))
   assert sum(by[v[1]+50]['finish']<=360.006 for v in x['choices'])==int(r['cargo'])
   w.writerow([*key,*[r[c] for c in cols],' '.join(map(str,sorted(rides))) if not x['reserve'] else ''])
assert seen==set(rows)
print(len(seen),'replays matched to event logs. First pickup deviation, rides, returns, delivered cargo checked.')
