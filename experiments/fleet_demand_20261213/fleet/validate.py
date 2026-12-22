from check import *
from pathlib import Path
import hashlib
if not __debug__:raise RuntimeError
target=Path(sys.argv[1])
for p,h in json.loads((base/'source.json').read_text()).items():
 assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
rows=list(csv.DictReader((target/'results.csv').open(encoding='utf-8-sig')))
routes=json.loads(gzip.decompress((target/'routes.gz').read_bytes()))
cases=data()['scenes'];c={r['i']:r for r in cases};ds={i:all_data(x['s']) for i,x in c.items()}
assert len(rows)==len(routes)==7808
old={(r['scene'],r['key'],r['fixed']):r['routes'] for r in json.loads(gzip.decompress((base/'results/routes.gz').read_bytes()))}
obs={};units=[];trips=0
for row,x in zip(rows,routes):
 i,key,f=x['scene'],x['key'],x['fixed']
 l,rep=x['level'],x['rep']
 assert (int(row['scene']),row['key'],int(row['fixed']),int(row['level']),int(row['rep']))==(i,key,f,l,rep)
 d=ds[i];b,h=map(int,key.split('_'))
 orig=c[i]['ref'];rs=x['routes']
 assert len(orig)==len(rs)<=9 and len(set(sum(rs,[])))==len(sum(rs,[]))
 if l==100:assert rs==old[i,key,f]
 trips+=len(rs)
 ref=[route(d,r) for r in orig];q=[route(d,r) for r in rs]
 cap=match(ref);n,slots=fleet(q)
 assert n==match(q) and (not f or n<=cap)
 z=[];freight={};share=0
 for j,(a,r,y) in enumerate(zip(ref,rs,q)):
  assert [v for v in r if d['p'][v-1]]==orig[j] and y['pax'].keys()==a['pax'].keys()
  assert y['freight'].keys()<=set(x['orders'])
  for u,(st,dr) in y['pax'].items():
   ot,du=a['pax'][u];z.append([max(0,st-ot),max(0,dr-du)])
  freight.update(y['freight']);share+=len(y['shared'])
 wait,ride=list(zip(*z))
 assert max(wait)<=b+.006 and max(ride)<=h+.006
 km=sum(y['km']for y in q)-sum(y['km']for y in ref)
 metrics=dict(done=len(freight),ok=sum(freight.values()),km=km,delay=fmean(wait),ride=fmean(ride),w90=pct(wait,.9),r90=pct(ride,.9),passengers=len(wait),trips=len(ref),cap=cap,need=n,extra=max(0,n-cap),orders=len(x['orders']))
 for k,v in metrics.items():close(row[k],v)
 metrics.update(shared=share,over5=sum(m>5.006 for m in ride))
 units.append(dict(scene=i,rep=rep,level=l,policy=key+'_'+str(f),**metrics))
 obs[i,key,f,l,rep]=(set(x['orders']),set(freight),{o for o,v in freight.items() if v})
assert len(obs)==7808
write(target/'checked.csv',units)
changes=[]
for i in c:
 for k,f in [('5_999',0),('5_999',1),('5_5',1),('0_0',1)]:
  hi=obs[i,k,f,100,0]
  for rep in range(30):
   lo=obs[i,k,f,50,rep];m=obs[i,k,f,75,rep];assert lo[0]<=m[0]<=hi[0]
   changes.append(dict(scene=i,policy=k+'_'+str(f),rep=rep,gain=len(hi[1]-lo[1]),lost=len(lo[1]-hi[1]),gain_ok=len(hi[2]-lo[2]),lost_ok=len(lo[2]-hi[2]),new_demand_ok=len(hi[2]-lo[0]),lost_late=len((lo[2]-hi[2])&hi[1])))
write(target/'changes.csv',changes)
print(len(rows),trips)
