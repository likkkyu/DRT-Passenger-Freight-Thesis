from pathlib import Path
import pandas as pd, numpy as np,gzip,json
from collections import Counter
from math import isclose
raw=[]
for f in sorted(Path('supp').glob('*.gz')):
 a=json.load(gzip.open(f));b=json.load(gzip.open(Path('fresh')/f.name))
 ref={(q['rep'],q['policy']):q for q in b}
 assert len(a)==660
 for z in a:
  j,k=z['rep'],z['policy']
  if k=='B' or k.endswith('_10'):
   assert z['digest']==ref[j,k.split('_')[0]]['digest']
  if k=='B':continue
  p=ref[j,'B']
  assert z['trip']==p['trip'] and z['pax']==p['pax']
  assert len(set(z['lost']))-len(set(z['recovered']))==p['paxok']-z['paxok']
  assert 0<=z['both']<=z['cargo']<=z['accepted']
  assert abs(z['money']-8*z['cargo']+z['km']-p['km']+13.4*(z['overtime']-p['overtime']))<1.e-7
 for z in a+[q for q in b if q['policy'].startswith('T')]:
  if z['policy']=='B':continue
  raw.append([z[k] for k in ('scene','rep','policy','both','loss','money','net')])
d=pd.DataFrame(raw,columns='scene rep policy both loss money net'.split())
assert len(d)==95*30*27 and not d.duplicated(['scene','rep','policy']).any()
d=d.merge(pd.read_csv('folds.csv'),validate='many_to_one')
w=pd.read_csv('supp_weights.csv');df=pd.read_csv('supp_estimates.csv')
for target in [.85,.75,.95]:
 for method in ['cv','aligned']:
  for g in 'TMFJ':
   vals=[]
   for fold in (list(range(5)) if method=='cv' else [-1]):
    z=w[(w.target==target)&(w.family==g)&(w.fold==fold)].iloc[0]
    if pd.isna(z.p_left):break
    train=d[d.test_fold!=fold];test=d if fold==-1 else d[d.test_fold==fold]
    v=train.groupby('policy').both.mean()
    assert 0<=z.p_left<=1 and abs(z.p_left*v[z.left]+z.p_right*v[z.right]-target*v.T10)<1e-7
    m=test.groupby('policy')[['both','loss','net','money']].mean()
    vals.append(m.loc[z.left]*z.p_left+m.loc[z.right]*z.p_right)
   res=df[(df.goal==target)&(df.kind==method)&(df.policy==g)].set_index('metric')
   if len(vals)!=(5 if method=='cv' else 1):
    assert np.isnan(res.loc['both','mean']);continue
   for k,num in (sum(vals)/len(vals)).items():assert abs(res.loc[k,'mean']-num)<1.e-7
print('PASS 62700 combination replays, 11400 reference hashes, 3 targets, 4 families, mixture arithmetic, held-out scoring')
