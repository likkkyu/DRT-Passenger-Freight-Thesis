"""Cross-check by passenger/freight service intervals and elapsed clock, not vehicle load."""
from pathlib import Path
import csv,gzip,json,collections,math
h=Path(__file__).resolve().parent;e=h.parent
def rows(f):
 with (h/f).open() as fp:yield from csv.DictReader(fp)
ledger={(int(x['scene']),int(x['rep']),x['arm'],int(x['order'])):x for x in rows('orders.csv')}
dist={(int(x['scene']),int(x['rep']),x['arm'],int(x['trip'])):x for x in rows('trips.csv')}
checks=0;matches=0
for i in range(32):
 for rep in range(6):
  path=e/'ch5_20261210'/f'fixed{i}.json' if not rep else e/'ch5_stability_20261211'/f'synthetic_{i}_{rep-1}.json'
  data=json.loads(path.read_text())
  for arm,y in data['results'].items():
   events=y['log'];per=collections.defaultdict(list)
   for z in events:
    if 'trip' in z:per[z['trip']].append(z)
   for k,ev in per.items():
    key=(i,rep,arm,k);x=dist[key]
    st={z['node']:z for z in ev if z['event']=='service'}
    sets={b for b in st if b<=50}
    p={b for b in sets if data['types'][b-1]};f=sets-p
    legs=[(z['time'],z.get('arrival',z.get('returned'))) for z in ev if z['event'] in ['leg_start','return_leg_start']]
    def inside(b,t):return st[b]['finish']<=t<st[b+50]['arrival']
    miles=[0.]*4;common=set()
    for a,b in legs:
     if b-a<1.e-12:continue
     t=(a+b)/2;pp=any(inside(g,t) for g in p);ff={g for g in f if inside(g,t)}
     miles[pp+2*bool(ff)]+=(b-a)/2.4
     if pp:common.update(ff)
    assert all(abs(float(x[c])-v)<1.e-6 for c,v in zip(['empty','pkm','fkm','mixed'],miles))
    checks+=1
    for v in sets:
     r=ledger[i,rep,arm,v]
     assert r['mode']==('pax' if v in p else 'joint' if v in common else 'separate' if p else 'freight')
     assert int(r['dyn'])==int(data['rel'][str(v)]>0)
     matches+=1
assert checks==len(dist)==4048 and len(ledger)==matches==23801
print(checks,matches)
new={(int(x['scene']),x['arm'],int(x['level'])):x for x in rows('guard_runs.csv')}
for (i,arm,level),q in new.items():
 x=json.load(gzip.open(h/f'raw/{i:02d}-{arm}-{level}.json.gz'))
 ref=json.load((e/f'ch5_20261210/fixed{i}.json').open())
 st={z['node']:z for z in x['events'] if z['event']=='service'}
 dyn={b for b in st if b<=50 and ref['rel'][str(b)]>0}
 assert len(dyn)==int(q['dyn']) and sum(ref['types'][b-1] for b in dyn)==int(q['dynP'])
 for k,v in x['promises'].items():
  b=int(k)
  if not ref['types'][b-1]:continue
  assert st[b]['start']-v['pickup_start']<=5.0060001
  if level==3:assert st[b]['start']>=v['pickup_start']-5.0060001
 if i==7 and arm=='resequence':
  route=[z['node'] for z in x['events'] if z['event']=='service' and z['trip']==x['promises']['46']['trip']]
  assert route[route.index(46)+1:route.index(96)]==([43,60,38,27] if level==1 else [])
  assert [ref['types'][b-1] for b in [46,43,10,38,27]]==[1,1,1,0,0]
  print(i,arm,level,route)
assert len(new)==192
print('all independent checks passed')
