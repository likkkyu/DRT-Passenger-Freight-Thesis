"""Check commitments, trips, booking ids, chains and paired effects."""
from pathlib import Path
import sys, csv, gzip, json, math
from statistics import fmean
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
from reference_check import route,fleet,pct
from study import data,write
if not __debug__:raise RuntimeError
def match(q):
 # Link return to a feasible next departure on a different trip, each at most once.
 who={}
 def assign(i,seen):
  for j,t in enumerate(q):
   if j not in seen and q[i]['ret']+5<=t['dep']:
    seen.add(j)
    if j not in who or assign(who[j],seen):
     who[j]=i
     return True
  return False
 for i in range(len(q)):assign(i,set())
 return len(q)-len(who)
def all_data(s):
 return dict(p=[round(v*15) for v in s['demand_passenger']],f=[round(v*20) for v in s['demand_cargo']],
  w=[[(t-10)*60 for t in a]for a in s['time_windows']],a={(i,j):(v,s['road_travel_time_matrix_hours'][i][j]*60) for i,g in enumerate(s['road_distance_matrix_km']) for j,v in enumerate(g)})
def close(a,b): assert abs(float(a)-b)<1e-6,(a,b)
def run(target):
 rows=list(csv.DictReader((target/'results.csv').open(encoding='utf-8-sig')))
 routes=json.loads(gzip.decompress((target/'routes.gz').read_bytes()))
 cases=data()['scenes'];c={r['i']:r for r in cases};ds={i:all_data(x['s']) for i,x in c.items()}
 stats={};trips=[];tally=[];groups={};obs={}
 assert len(rows)==len(routes)==768 and len(c)==32
 for row,x in zip(rows,routes):
  i,key,f=x['scene'],x['key'],x['fixed']
  assert (int(row['scene']),row['key'],int(row['fixed']))==(i,key,f)
  d=ds[i];b,h=map(int,key.split('_'))
  orig=c[i]['ref'];rs=x['routes']
  assert len(orig)==len(rs)<=9 and len(set(sum(rs,[])))==len(sum(rs,[]))
  ref=[route(d,r) for r in orig];q=[route(d,r) for r in rs]
  cap=match(ref);n,slots=fleet(q)
  assert n==match(q) and (not f or n<=cap)
  z=[];freight={};share=early=late=0
  for j,(a,r,y) in enumerate(zip(ref,rs,q)):
   assert [v for v in r if d['p'][v-1]]==orig[j] and y['pax'].keys()==a['pax'].keys()
   assert y['freight'].keys()<=set(c[i]['orders'])
   for u,(st,dr) in y['pax'].items():
    ot,du=a['pax'][u];z.append([max(0,st-ot),max(0,dr-du)])
   freight.update(y['freight']);share+=len(y['shared'])
   early+=int(y['dep']<a['dep']-.006);late+=int(y['ret']>a['ret']+.006)
   trips.append(dict(scene=i,key=key,fixed=f,trip=j+1,vehicle=slots[j],orig_dep=a['dep'],orig_ret=a['ret'],dep=y['dep'],ret=y['ret'],orders=' '.join(map(str,sorted(y['freight']))),timely=' '.join(str(k)for k,v in sorted(y['freight'].items()) if v)))
  deltas=list(zip(*z));wait,ride=deltas
  assert max(wait)<=b+.006 and max(ride)<=h+.006
  km=sum(y['km']for y in q)-sum(y['km']for y in ref)
  metrics=dict(done=len(freight),ok=sum(freight.values()),km=km,delay=fmean(wait),ride=fmean(ride),w90=pct(wait,.9),r90=pct(ride,.9),passengers=len(wait),trips=len(ref),cap=cap,need=n,extra=max(0,n-cap))
  for k,v in metrics.items():close(row[k],v)
  metrics.update(shared=share,early=early,late=late,altered=int(n>cap),over5=sum(m>5.006 for m in ride),peak=max(ride))
  groups.setdefault((key,f),[]).append(metrics)
  obs[i,key,f]=(set(freight),{o for o,v in freight.items() if v})
 assert len(obs)==768
 for (key,f),sub in groups.items():
  assert len(sub)==32 and sum(v['passengers']for v in sub)==958 and sum(v['trips']for v in sub)==171
  totals={k:sum(v[k]for v in sub)for k in 'done ok extra altered shared early late over5'.split()}
  totals.update({k:fmean(v[k]for v in sub)for k in 'km delay ride w90 r90'.split()})
  totals['maxRide']=max(v['peak']for v in sub)
  tally.append(dict(key=key,fixed=f,**totals))
  if f:print(key,*[totals[k]for k in ['done','ok','shared','early','late']],*[round(totals[k],3) for k in ['delay','ride','km']])
  assert len({i for i,ki,fi in obs if (ki,fi)==(key,f)})==32
 write(target/'trips.csv',trips);write(target/'summary.csv',tally)
 b=(base/'draws.bin').read_bytes();assert len(b)==640000
 draws=[b[j:j+32]for j in range(0,len(b),32)]
 diffs=[]
 pairs=[((k,1),(k,0)) for k,f in groups if f]+[((a,f),(b,f))for f in (0,1)for a,b in [('10_999','0_999'),('999_15','999_0'),('999_15','999_10'),('5_5','0_0'),('5_5','5_999')]]
 for a,b in pairs:
  for j,m in enumerate(['done','ok']):
   changes=[(obs[i,*a][j],obs[i,*b][j])for i in c]
   v=[len(x)-len(y)for x,y in changes]
   z=[sum(v[i]for i in draw)/32 for draw in draws]
   r=dict(A=a[0],Af=a[1],B=b[0],Bf=b[1],metric=m,avg=fmean(v),lo=pct(z,.025),hi=pct(z,.975),pos=sum(k>0 for k in v),neg=sum(k<0 for k in v),same=sum(k==0 for k in v),both=sum(len(x&y)for x,y in changes),Aonly=sum(len(x-y)for x,y in changes),Bonly=sum(len(y-x)for x,y in changes))
   diffs.append(r)
   if a[1]==1 and (a[0] in ('0_0','5_5','5_999') or b[1]==1):print(*r.values())
 write(target/'paired.csv',diffs)
if __name__=='__main__':run(Path(sys.argv[1]))
