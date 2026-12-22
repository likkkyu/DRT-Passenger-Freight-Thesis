"""Read-only verification of a captured Mac file list and the two imported archives."""
import sys,csv,statistics,datetime
from collections import Counter,defaultdict
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'wtc_shared_decoder_20261221'))
from experiment import *
from formal_worker import check_files
from budget import validate,pair
from protocol import DATA
snap=ROOT/'outputs/wtc_autodl_split_20261221/progress_2041'
old,new=[snap/'outputs'/k for k in ['wtc_autodl_20261221','wtc_autodl2_20261221']]
transfer=ROOT/'outputs/wtc_autodl_20261221/transfer.json'
loc=read(DEST/'manifest.json')
check_files(loc)
assert verify_inputs()==loc['inputs']
from formal_queue import plan as make_plan
assert make_plan()==loc
print(stamp(), 'local files verified',flush=True)
paper={(int(r['n']),int(r['i'])):r for r in csv.DictReader((ROOT/'wtc2027_zh/核验_每档200例_20261221/audit800.csv').open(encoding='utf-8-sig'))}
rows={n:dataset(n) for n in SIZES}
records=defaultdict(dict)
start=stamp()
files={b:sorted((b/'raw').glob('*/*.json')) for b in [DEST,old,new]}
hundred=ROOT/'outputs/wtc_autodl_20261221/progress_1639/cloud_1639'
assert sha(hundred/'manifest.json')==sha(old/'manifest.json')
files[hundred]=sorted((hundred/'raw/100').glob('*.json'))
for base,paths in files.items():
 plan=read(base/'manifest.json')
 if base!=DEST:
  assert plan['mac_id']==sha(DEST/'manifest.json') and plan['transfer']==sha(transfer)
  assert plan['budgets_s']==loc['budgets_s']
 run=sha(base/'manifest.json')
 for f in paths:
  r=read(f);n,i,m,j=[r[k] for k in ('n','i','method','repeat')]
  assert 0<=i<200 and m in METHODS and j in range(1 if m=='DRL' else 5)
  assert f.name==f'{i:03d}_{m}_{j}.json' and f.parent.name==str(n)
  assert (m,j) not in records[n,i]
  validate(rows[n][i],r,m,j,loc['budgets_s'][str(n)],run,False,config(n)['profile'])
  if m=='DRL':
   orig=paper[n,i];a=r['best']['audit']
   assert orig['scenario']==r['scenario'] and orig['plan_sha']==a['plan_sha'] and int(orig['total'])==a['total']
   assert abs(float(orig['objective'])-a['objective'])<.02
  records[n,i][m,j]=r
 print(start,base.name,len(paths),flush=True)
for n in SIZES:
 g=[r for (k,_),r in records.items() if k==n]
 paired=0
 for recs in g:
  for j in range(5):
   if ('GA',j) in recs and ('SA',j) in recs:
    pair(recs['GA',j],recs['SA',j]);paired+=1
 print(n,'complete',sum(len(r)==11 for r in g),'paired',paired)
 for method in METHODS:
  z=[r for recs in g for (m,j),r in recs.items() if m==method]
  if not z:continue
  print(method,len(z),'miss',sum(a['no_submit'] for a in z),'max_gap',max(a['max_score_gap'] for a in z),'mean_completed',round(statistics.mean(a['completed'] for a in z),2),'min',min(a['completed'] for a in z),'repeats',sum(a['unique']<a['completed'] for a in z))
  if method=='GA':print('GA gen',statistics.mean(a['stats']['generations'] for a in z),'zero',sum(a['stats']['generations']==0 for a in z))
  if n==25 and method!='DRL':
   for l,h in [('08:00','19:30'),('19:30','20:00'),('20:00','20:40'),('20:40','21:06')]:
    t=[a for a in z if l<=a['started'][11:16]<h]
    if t:print(l,len(t),[round(statistics.mean(v),3) for v in [[a['cpu_s']/a['elapsed_s'] for a in t],[a['completed'] for a in t]]])
sc=snap/'scip_long_1221'
for f in sorted((sc/'formal').glob('*.json')):
 r=read(f);n,i=r['n'],r['i'];x=rows[n][i]
 assert r['plan']==sha(sc/'plan.json') and r['scenario']==x['scenario']
 for step in r['trace']:
  a=replay(x['sample'],step['actions'],n,config(n)['profile'])
  assert a['plan_sha']==step['audit']['plan_sha'] and abs(a['objective']-step['obj'])<.02
 q=records[n,i].get(('GA',0)) or records[n,i].get(('SA',0))
 if q:assert q['init_sha']==r['init_sha'] and q['trace'][0][3]==a['plan_sha'][:20]
 print('SCIP',n,i,r['status'],len(r['trace']),r['improved_s'],bool(q))

for n in SIZES:
 cases=[v for (size,i),v in records.items() if n==size and len(v)==11]
 print(n,'cases',len(cases))
 for m in METHODS:
  gg=[r for rs in cases for (key,j),r in rs.items() if key==m]
  print(m,'records',len(gg),'best missed max order count',sum(r['best']['audit']['total']<max(a[2] for a in r['trace'] if a[0]<=r['cap_s']*1e9) for r in gg),'different 500/620',sum(any(min((a for a in r['trace'] if a[0]<=r['cap_s']*1e9),key=lambda a:a[1]+(coef-575)*(n-a[2]))[3]!=r['best']['audit']['plan_sha'][:20] for coef in (500,620)) for r in gg))
  if m!='DRL':
   print('median unique',statistics.median(r['unique'] for r in gg),'median cpu share',statistics.median(r['cpu_s']/r['elapsed_s'] for r in gg))
   if m=='SA':print('SA accepted +1 decline probability at T0',math.exp(-575/50),'mean changed',statistics.mean(r['stats']['changed'] for r in gg))
