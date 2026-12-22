"""Optional cross-check of the three event tables with a local thesis. Requires python-docx."""
from pathlib import Path
import csv,sys
from docx import Document
if not __debug__:raise RuntimeError("Enable assertions")
root=Path(__file__).resolve().parent/'results'
def read(name):return list(csv.DictReader((root/(name+'.csv')).open(encoding='utf-8-sig')))
stops=read('stops')
changes=read('changes')
states=read('states')
d=Document(sys.argv[1])
def cells(n):
 return [[c.text.strip()for c in row.cells]for row in d.tables[n].rows[1:]]
def sel(scene,kind):return [z for z in stops if z['scene']==str(scene) and z['kind']==kind]
def num(n):return f'{float(n):.2f}'
for n,scene in [(28,0),(29,4)]:
 assert cells(n)==[[r['action'],num(r['arr']),num(r['start']),r['pax'],r['cargo']]for r in sel(scene,'d2')]
a={r['node']:num(r['start'])for r in sel(1,'pool')}
assert cells(-1)==[[r['action'],a.get(r['node'],'—'),num(r['arr']),num(r['start']),r['pax'],r['cargo']]for r in sel(1,'executed')]
assert [sum(int(r[k])>0 for r in states)for k in ['d1','d2','pool1','pool2','exact']]==[57,67,65,68,71]
assert sum(not int(r['pool_d1'])and int(r['own'])for r in changes)==1
assert [r['d1'] for r in states if r['scene']=='0' and r['snapshot']=='139']==['6']
def pick(scene,kind,node):
 r,=[r for r in sel(scene,kind)if r['node']==str(node)]
 return r
assert [num(pick(4,k,93)['ride'])for k in ('base','d2','executed')]==['9.48','35.49','38.50']
assert num(float(pick(4,'base',43)['start'])-float(pick(4,'d2',43)['start']))=='5.80'
r=pick(1,'executed',64)
assert num(float(r['start'])-float(r['late']))=='7.47'
print('22 rows and 120 cells verified')
