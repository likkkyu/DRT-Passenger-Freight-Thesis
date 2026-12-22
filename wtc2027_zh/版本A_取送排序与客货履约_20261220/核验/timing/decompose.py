"""Post-hoc identities, no retraining. For common freight compare paired deadlines on exactly the same orders."""
from pathlib import Path
import sys
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent))
from audit import *
raw=[];eff=[]
for n in [100,200]:
 data=load(out/f'times{n}.jsonl');items={(q['i'],q['arm']):q for q in data}
 ds=cases(n,20261220+n,30)+cases(n,20270220+n,70)
 def ids(i,k):
  d=items[i,k];assert d['scenario']==digest(ds[i])
  t=resume(ds[i],d['actions'])
  def comb(field):return set().union(*(x[field]for x in t))
  f=comb('f');p=comb('p');o=f&comb('ontime')
  assert len(f)==d['audit']['cargo'] and len(p)==d['audit']['passenger'] and len(o)==d['audit']['ontime_cargo']
  return p,f,o
 for k in ['TW','NN']:
  vs=[]
  for i in range(100):
   p,f,a=ids(i,'DRL');q,g,b=ids(i,k)
   common=f&g
   fields={'p_added':len(p-q),'p_lost':len(q-p),'p_diff':len(p)-len(q),
     'f_added':len(f-g),'f_lost':len(g-f),'f_diff':len(f)-len(g),'f_common':len(common),
     'ot_recovered':len((a-b)&common),'ot_slipped':len((b-a)&common),
     'ot_common_diff':len(a&common)-len(b&common),'ot_added':len(a-g),'ot_lost':len(b-f),
     'ot_exclusive_diff':len(a-g)-len(b-f),'ot_diff':len(a)-len(b),'late_diff':len(f-a)-len(g-b)}
   assert fields['ot_diff']==fields['ot_common_diff']+fields['ot_exclusive_diff']==fields['f_diff']-fields['late_diff']
   assert fields['ot_common_diff']==fields['ot_recovered']-fields['ot_slipped']
   raw.append(dict(n=n,i=i,rule=k,**fields))
   vs.append(list(fields.values()))
  for name,sl in [('old30',slice(0,30)),('new70',slice(30,None)),('all100',slice(None))]:
   v=np.array(vs,dtype=float)[sl];w=weights(len(v),2026122033+n).astype(float);answers=w@v/len(v)
   for j,f in enumerate(fields):eff.append(dict(n=n,group=name,rule=k,metric=f,**ci(answers[:,j])))
   if k=='TW' and name=='all100':print(n,k,name,dict(zip(fields,answers[0].tolist())))
save(out/'decomposition.csv',eff);save(out/'decomposition_cases.csv',raw)
for z in csv.DictReader((out/'diff.csv').open(encoding='utf-8-sig')):
 if int(z['n'])>=100 and z['metric']=='otf':
  x=next(a for a in eff if a['n']==int(z['n'])and a['rule']==z['arm']and a['group']==z['group']and a['metric']=='ot_diff')
  for key in ('diff','lo','hi'):assert abs(float(x[key])-float(z[key]))<1e-7
print('Matched all counts, confidence intervals and identities.')
