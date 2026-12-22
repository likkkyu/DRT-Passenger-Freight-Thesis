"""Re-execute archived scenarios. Decompose the service contrast by original booking ID."""
import csv,gzip,json,hashlib,time
from pathlib import Path
from multiprocessing import Pool
import operate as o
# The two archived drivers were executed in separate processes. Loading both
# through runpy stacks wrapper classes unless the original simulator is restored.
o.orig.Online=o.mod['OnlineBase']
o.orig.case=o.mod['basecase']
import flexible as a
assert a.mod['OnlineBase'] is o.mod['OnlineBase']
assert a.mod['basecase'] is o.mod['basecase']
o.orig.Online=o.mod['Floor']
o.orig.case=o.mod['isolated']
g=Path(__file__).resolve().parent
def val(r):
 return int(r['scene']),int(r['rep']),r['supply'],r['arm']
def load(name):
 with gzip.open(g/name,'rt') as fp:q={val(r):r for r in csv.DictReader(fp)}
 assert len(q)==5760
 return q
old=[load(name) for name in ('runs.csv.gz','flexible.csv.gz')]
def action(i):
 start=time.monotonic();z=json.loads((g/'flex'/f'{i:03}.json').read_text())
 _,h,_,tw,p,_,_,tar,_,_=o.ck.inputs(i,'B')
 records=[]
 for j in range(30):
  for arm,r in [('B1',0),('B2',10),('B3',20)]:
   for flex in [0,1]:
    allrows=[]
    for supply in ['full','less']:
     if flex:row,x=a.reduced(i,j,arm,r,z[supply=='full'])
     elif supply=='less':row,x=o.reduced(i,j,arm,r)
     else:
      x=o.mod['trial'](i,j,arm,r,0)
      row=o.mod['record'](x,0)[0]
      row.update(base_n=len(tar),unserved=0)
     row['supply']=supply
     expected=old[flex][i,j,supply,arm]
     for k,v in expected.items():
      if k in ('supply','arm'):assert v==row[k]
      else:assert abs(float(v)-row[k])<1e-7,(i,j,supply,arm,flex,k,v,row[k])
     svc={e['node']:e for e in x['log'] if e['event']=='service'}
     st=[]
     for v,t0 in sorted(tar.items()):
      if v not in svc:
       assert supply=='less' and v in (z[0] if flex else o.plans[i])['unserved']
       st.append('x');continue
      u,b=svc[v],svc[v+50]
      assert u['start']>=t0-.00001
      ok=(u['start']<=min(tw[v,1],t0+5)+.006 and b['arrival']<=tw[v+50,1]+.006 and b['finish']<=360.006 and b['start']-u['finish']<=min(70,h[v,v+50]+30)+.006)
      st.append('1' if ok else '0')
     assert st.count('1')==row['paxok'] and st.count('x')==row['unserved']
     allrows.append(''.join(st))
    records.append([flex,i,j,arm,','.join(map(str,sorted(tar))),*allrows])
 print(i,len(records),round(time.monotonic()-start,2),flush=True)
 return records
if __name__=='__main__':
 for line in (g/'inputs.sha256').read_text().splitlines():
  h,name=line.split('  ',1);assert hashlib.sha256((g.parents[1]/name).read_bytes()).hexdigest()==h
 with Pool(4) as pool:rows=pool.map(action,sorted(o.plans),chunksize=1)
 with gzip.open(g/'states.csv.gz','wt') as f:
  w=csv.writer(f);w.writerow('flex scene rep arm ids full less'.split())
  for group in rows:w.writerows(group)
 print('independent comparisons to archive',2*sum(map(len,rows)))
