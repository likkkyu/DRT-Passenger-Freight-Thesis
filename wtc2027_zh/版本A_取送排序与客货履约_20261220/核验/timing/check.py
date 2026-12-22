"""Rebuild the dispatch metrics from raw routes, then compare against a second bootstrap."""
from pathlib import Path
import sys
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent))
from audit import *
mf=json.loads((out/'manifest.json').read_text())
assert mf['ended'] and mf['threads']==[1,1]
for k,h in mf['sources'].items():assert sha(out/k)==h
# The historical replay also counted co-presence on zero-length arcs.
# Recompute its numerator and tabulate every zero-only pair separately.
def shared(c,seq,n):
 xy=[c['depot']]+c['loc']; prev=0;p=set();f=set();both=set();actual=set()
 for j in seq:
  if j==2*n+1:continue
  if p and f:
   both.update(f)
   if xy[prev]!=xy[j]:actual.update(f)
  if j:
   m=(j-1)%n+1;ss=p if c['node_type'][m-1]==1 else f
   if j<=n:ss.add(m)
   else:ss.remove(m)
  prev=j
 return both,actual
zeros=[]
rows=[]; allstats=[]; diff=[]; influence=[]
arms=['DRL','TW','NN']
for n in (25,50,100,200):
 fp=out/f'times{n}.jsonl'; cfg=mf['config'][str(n)]
 assert cfg['done']==sha(fp) and sha(Path(cfg['cfg']['path']))==cfg['cfg']['sha256']
 dat=load(fp); ds=cases(n,20261220+n,30)+(cases(n,20270220+n,70) if n>=100 else [])
 assert [digest(s)for s in ds]==cfg['scenes'] and len(cfg['scenes'])==len(set(cfg['scenes']))
 assert [[a['i'],a['arm']]for a in dat]==cfg['order']
 assert len(dat)==len(ds)*3
 codes={}
 for a in dat:
  i=a['i'];k=a['arm'];case=ds[i];au=a['audit']
  assert (i,k) not in codes and a['status']=='ok' and a.get('same',True)
  assert a['scenario']==digest(case) and len(a['actions'])==len(a['cumulative']) and sorted(a['cumulative'])==a['cumulative']
  assert a['calls']==a['cumulative'][-1] and au['plan_sha']==digest(a['actions'])
  tt=resume(case,a['actions']);r=get(tt)
  co,positive=shared(case,a['actions'],n)
  assert r['mix']==len(positive) and au['co_count']==len(co)
  if co!=positive:zeros.append(dict(n=n,i=i,arm=k,zero_only=' '.join(map(str,sorted(co-positive))),positive=len(positive),all=len(co)))
  for key,j in [('served','total'),('p','passenger'),('f','cargo'),('ot','ontime'),('otf','ontime_cargo'),('dist','km'),('joint','co_km'),('trips','trips')]:
   assert math.isclose(r[key],au[j],abs_tol=1e-8),(n,i,k,key,r[key],au[j])
  assert au['pn']==case['node_type'][:n].count(1) and au['pn']+au['cn']==n
  r.update(n=n,i=i,arm=k,pn=au['pn'],cn=au['cn'],seconds=a['seconds'],cpu=a['cpu'],calls=a['calls'],mixtrips=sum(t['shared']>0 for t in tt),sha=au['plan_sha'])
  rows.append(r);codes[i,k]=r
 for label,ids in [('old30',range(30))]+([('new70',range(30,100)),('all100',range(100))] if n>50 else []):
  w=weights(len(ids),2026122033+n).astype(float)
  st={}
  for k in arms:
   def val(f):return np.array([codes[i,k][f] for i in ids],dtype=float)
   def v(f):return w@val(f)
   stats={j:v(j)/len(ids) for j in ('otf','ot','trips','dist','calls','cpu','seconds','joint','mix','stagger','solo','ltf','pn','cn')}
   stats.update({j+'_count':v(j)/len(ids) for j in ['served','p','f']})
   stats.update(served=100*v('served')/(n*len(ids)),p=100*v('p')/v('pn'),f=100*v('f')/v('cn'),otpct=100*v('otf')/v('cn'),mixtrip_pct=100*v('mixtrips')/v('trips'),mixkm_pct=100*v('joint')/v('dist'))
   for j,data in stats.items():
    st[k,j]=data
    a=ci(data);allstats.append(dict(n=n,group=label,size=len(ids),arm=k,metric=j,mean=a['diff'],lo=a['lo'],hi=a['hi']))
   if k!='DRL':
    for j in stats:diff.append(dict(n=n,group=label,arm=k,metric=j,drl=st['DRL',j][0],rule=st[k,j][0],**ci(st['DRL',j]-st[k,j])))
   for key in ['seconds','cpu','calls']:
    data=val(key)
    influence.append(dict(n=n,group=label,arm=k,metric=key,median=np.median(data),q95=np.percentile(data,95),maximum=data.max(),minimum=data.min()))
  f=lambda j:round(st['DRL',j][0]-st['TW',j][0],3)
  print(n,label, 'DRL total/p/f/OTF/trips/km/t/cpu',*[round(st['DRL',j][0],3)for j in ('served','p','f','otf','trips','dist','seconds','cpu')], 'delta vs TW',*[f(j) for j in ('served','p','f','otf','trips','dist','seconds','calls')])
save(out/'zero_only.csv',zeros);print('Zero-only overlaps retained as non-shared:',len(zeros));save(out/'routes.csv',rows);save(out/'metrics.csv',allstats);save(out/'diff.csv',diff);save(out/'spread.csv',influence)
other=list(csv.DictReader((root/'crosscheck/paired.csv').open(encoding='utf-8-sig')))
assert len(other)==80
for row in other:
 m={'total':'served','passenger':'p','cargo':'f','ontime_cargo':'otf','km':'dist','ontime':'ot'}.get(row['metric'],row['metric'])
 rec=next(x for x in diff if x['n']==int(row['n']) and x['group']==row['group'] and x['arm']==row['comparator'] and x['metric']==m)
 for j,k in [('drl','drl'),('rule','rule'),('diff','drl_minus_rule'),('lo','ci025'),('hi','ci975')]:
  assert abs(rec[j]-float(row[k]))<1e-7,(j,rec,row)
print('All',len(rows),'audit replays and',len(other),'independent paired intervals agree.')
