from pathlib import Path
import hashlib,json,csv,gzip
from docx import Document
from collections import defaultdict
g=Path(__file__).resolve().parent;w=Path('/tmp/ky_budget13')
d=Document(next(w.glob('李*docx')))
def rows(t):return [[c.text for c in r.cells] for r in d.tables[t].rows][1:]
def archive(f):
 with gzip.open(f,'rt') as x: return list(csv.DictReader(x))
records=archive(g/'runs.csv.gz')
other=archive(g/'sequence.csv.gz')
assert len(records)==30720 and len(other)==5760
Z=defaultdict(list);hashes=set()
for r in records:
 k=(r['arm'],int(r['reserve']),int(r['budget']))
 Z[k].append(r);hashes.add(r['run_hash'])
assert len(hashes)==30720
for s in (g/'oracle.log').read_text().strip().splitlines()[1:]:assert s.split()[-1] in hashes
src=g.parent/'dynamic_calibrated_20261212'
pax={(int(r['scene']),int(r['rep'])):r for r in csv.DictReader((src/'runs.csv').open()) if r['cv']=='0.2' and r['arm']=='B1'}
assert len(pax)==960
for f in (g/'raw').glob('*.json.gz'):
 main=json.load(gzip.open(f));adj=json.load(gzip.open(g/'order'/f.name))
 assert main[15]==adj[3]
for v in Z.values():
 assert len(v)==960
 assert len({(row['scene'],row['rep']) for row in v})==960
def av(r,c):return sum(float(x[c]) for x in r)/len(r)
def fmt(v,n=3):return f'{v:.{n}f}'.replace('-','−')
def number(s):return int(s.replace(' ',''))
intervals={int(r['budget']):r for r in csv.DictReader((g/'intervals.csv').open()) if r['metric']=='both' and r['plan']=='B' and r['contrast']=='D3-D2' and r['reserve']=='0'}
for row in rows(69):
 b=number(row[0]);r=Z['B3',0,b];a=av(Z['B2',0,b],'both');q=av(r,'both')
 h=intervals[b]
 ci='［'+fmt(float(h['lower']))+'，'+fmt(float(h['upper']))+'］'
 assert row[1:]==[fmt(a),fmt(q),fmt(q-a),ci,fmt(av(r,'caps'),1)],row
for row in rows(70):
 b=number(row[1]);buf=number(row[0]);r=Z['B3',buf,b]
 revenue=[]
 for t in r:
  y=pax[int(t['scene']),int(t['rep'])]
  cost=float(t['km'])-float(y['km'])+13.4*(int(t['overtime'])-int(y['overtime']))
  revenue.append([8*int(t[metric])-cost for metric in ('cargo','both')])
 val=[fmt(av(r,'both')),fmt(100*av(r,'overtime')/av(r,'trip'),2),fmt(100*av(r,'paxok')/av(r,'pax'),2)]+[fmt(sum(v)/960) for v in zip(*revenue)]
 assert val==row[2:],(val,row)
assert len(rows(69))==4 and len(rows(70))==8
a,c=Z['B3',0,1500],Z['B3',0,250000]
assert [round(960*(av(c,k)-av(a,k))) for k in ['cargo','both','paxok','overtime']]==[277,141,-174,63]
assert max(int(x['peak']) for x in records)==62880
print('PASS. 30720 + 5760 observations, 960 full-budget pairs, 8 Python cross-checks, both Word tables, event and cost arithmetic verified.')
