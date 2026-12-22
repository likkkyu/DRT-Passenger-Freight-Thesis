"""Independent arithmetic verification from the individual logs, without importing the estimation code."""
import csv, gzip, json, math,hashlib
from pathlib import Path
from collections import Counter,defaultdict
import pandas as pd,numpy as np
D=Path(__file__).resolve().parent
df=pd.read_csv(D/'estimates.csv')
def check(a,b):
 assert abs(a-b)<1e-7,(a,b)
for mode in ['check','dev','fresh']:
 counts=Counter();pairs=set();sample=defaultdict(Counter);rows=[]
 for f in sorted((D/mode).glob('*.gz')):
  records=json.load(gzip.open(f));B={x['rep']:x for x in records if x['policy']=='B'}
  assert len(B)==30
  for x in records:
   k=x['policy'];j=x['rep'];i=x['scene'];b=B[j]
   assert (i,j,k) not in pairs
   pairs.add((i,j,k));counts[k]+=1
   assert 0<=x['both']<=x['cargo']<=x['accepted']<=x['demand']
   assert len(set(x['lost']))==x['loss'] and not set(x['lost']).intersection(x['recovered'])
   t=sample[k];t.update({c:x[c] for c in ['both','loss','paxok','trip','pax','overtime','gain','money','money10','cargo','accepted']})
   check(x['money'],8*x['cargo']-x['km']+b['km']-13.4*(x['overtime']-b['overtime']))
   check(x['money10'],x['money']-(x['duration']-b['duration'])/6)
   if k=='J2':rows.append((i,j,x['loss'],x['both'],x['paxok']))
 n=counts['B'];assert all(v==n for v in counts.values())
 print(mode,n,len(counts),len(pairs))
 for k,t in sample.items():
  a=df[(df['mode']==mode)&(df.kind=='level')&(df.policy==k)].set_index('metric')
  for m in ['both','loss','accepted','money','money10','cargo','gain']:check(a.loc[m,'mean'],t[m]/n)
  check(a.loc['pax_pct','mean'],100*t['paxok']/t['pax']);check(a.loc['over_pct','mean'],100*t['overtime']/t['trip'])
  if k in ('B','T10','J2'):print(k,'both U ok net',t['both'],t['loss'],t['paxok'],t['loss']-t['gain'])
 if mode!='fresh':continue
 for z in csv.DictReader(open(D/'weights.csv')):
  q=float(z['target']);w=json.loads(z['weights']);kind=z['type'];g=z['strategy']
  if not w:
   assert kind=='standard' and df[(df.kind==kind)&(df.goal==q)&(df.policy==g)]['mean'].isna().all()
   continue
  check(sum(w.values()),1)
  for m in ['both','loss','money']:
   val=sum(s*sample[k][m] for k,s in w.items())/n
   row=df[(df.kind==kind)&(df.goal==q)&(df.policy==g)&(df.metric==m)].iloc[0]
   check(val,row['mean'])
   if kind=='standard' and m=='both':check(val,sample['T10']['both']*q/n)
print('PASS paired counts, ID checks, accounting, paired means, mixture weights and standardization')
