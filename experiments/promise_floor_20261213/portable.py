"""Offline checks of the additional tables. Python 3.9+. Run without -O."""
from pathlib import Path
import json,csv,gzip,math,statistics,collections
n=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError("use Python without -O")
group=collections.defaultdict(dict)
mapped={'原窗':-1,'提前5分钟':5,'按通知':0}
with gzip.open(n/'runs.csv.gz','rt',encoding='utf8') as stream:
 for r in csv.DictReader(stream):
  k=r['arm'],int(r['reserve']),int(r['lead']);pair=int(r['scene']),int(r['rep'])
  assert pair not in group[k]
  group[k][pair]=r
assert len(group)==30
keys=sorted(group['A1',0,-1])
assert len(keys)==960 and set(keys)=={(s,j) for s,_ in keys for j in range(30)}
check={}
for (a,t,l),g in group.items():
 base=group[a[0]+'1',0,l]
 assert sorted(g)==keys
 def total(col):return sum(int(i[col]) for i in g.values())
 assert [total(k) for k in ['trip','pax','demand']]==[5130,28740,18870]
 for k,row in g.items():
  ref=base[k]
  assert all(row[v]==ref[v] for v in ['pax','trip','demand'])
  assert int(row['paxok'])-int(ref['paxok'])==int(row['ref_recover'])-int(row['ref_lose'])
  for q,col in [('cargo','full'),('both','timely')]:
   delta=8*int(row[q])-float(row['km'])+float(ref['km'])-13.4*(int(row['overtime'])-int(ref['overtime']))
   assert abs(float(row[col])-delta)<1e-8
 if a.endswith('1'):
  vals=[100*total('held')/28740,100*total('overtime')/5130]+[100*total(x)/28740 for x in ('own5','ride','paxok')]
  check[a,t,l]=['%.2f'%v for v in vals]
 else:
  check[a,t,l]=['%.3f'%(total('both')/960),'%.2f'%(100*total('paxok')/28740)]+['%.3f'%(math.fsum(float(i[c]) for i in g.values())/960) for c in ['full','timely']]
c,d=json.loads((n/'table_values.json').read_text())
assert (len(c),len(d))==(6,12)
count=0
for r in c+d:
 if r[0].endswith('1'):a,t,l,values=r[0],0,mapped[r[1]],r[2:]
 else:a,t,l,values=r[0],int(r[1]),mapped[r[2]],r[3:]
 assert [v.replace('−','-') for v in values]==check[a,t,l],r
 count+=len(values)
assert count==78
print('All 78 results in tables 6-25c and 6-25d checked using 28,800 rows.')
with gzip.open(n/'witness.json.gz') as f:old,new=json.load(f)
for x in (old,new):
 events={e['node']:e for e in x['log'] if e['event']=='service'}
 r=events[81]['start']-events[31]['finish']
 print('B1 scene 6, rep 6. Order 31 rides %.6f min. Wait at pickup 41 %.6f min.'%(r,events[41]['start']-events[41]['arrival']))
 assert (r>53.60754311084747+.006)==(x['lead']==0)
for a,t in [('B2',10),('B3',20)]:
 b=group[a,t,0];ref=group[a,t,-1]
 for c in ['full','timely','both']:
  avg=lambda g,i:statistics.mean(float(g[i,j][c]) for j in range(30))
  vals=[avg(b,i) for i in sorted(set(x[0] for x in keys))]
  changes=[avg(b,i)-avg(ref,i) for i in sorted(set(x[0] for x in keys))]
  loo=[(math.fsum(vals)-v)/31 for v in vals]
  print(a,t,c,'on time (+,0,-)',*[sum((int(x>1e-6)-int(x<-1e-6))==k for x in vals) for k in [1,0,-1]],'mean',round(statistics.mean(vals),6),'change',round(statistics.mean(changes),6),'leave-one-scene-out range',round(min(loo),6),round(max(loo),6))
b=group['B3',20,0]
scenes=sorted({s for s,_ in b})
receipts=[math.fsum(float(b[s,j]['full']) for j in range(30)) for s in scenes]
empty=[s for s in scenes if not any(int(b[s,j]['accepted']) for j in range(30))]
assert (len(empty),sum(v>1e-6 for v in receipts),sum(v<-1e-6 for v in receipts))==(23,5,4)
assert all(abs(receipts[scenes.index(s)])<1e-6 for s in empty)
print('No freight in all 30 draws for 23 scenes. Positive net change in 5, negative in 4.')
