"""Compute published cells directly from the archived outcomes. Standard library."""
import csv, gzip, math, json, statistics
from pathlib import Path
from collections import defaultdict
g=Path(__file__).resolve().parent
A=[['排班方式','车次\n（趟）','安排客单\n（笔）','未安排\n（笔）','已排达标率\n（%）','达标覆盖率\n（%）','超时率\n（%）']]
B=[['排班','接货规则','多达标客单\n（笔）','多行驶\n（km）','交付计费\n（元）','双窗计费\n（元）','单位增支\n（元／笔）']]
for flex in [False,True]:
 pre='flex_' if flex else ''
 def label(x):return ('全车调整' if flex else '保留站序')+('维持' if x=='f' else '减班')
 with gzip.open(g/('flexible.csv.gz' if flex else 'runs.csv.gz'),'rt') as f:rows=list(csv.DictReader(f))
 assert len(rows)==5760
 Q=defaultdict(dict)
 for row in rows:
  key=row['supply'][0]+row['arm'][1];idx=int(row['scene']),int(row['rep'])
  assert idx not in Q[key] and int(row['reserve'])==dict(B1=0,B2=10,B3=20)[row['arm']]
  q=Q[key][idx]={k:float(row[k]) for k in 'pax trip paxok overtime km cargo both base_n unserved demand'.split()}
  assert q['base_n']==q['pax']+q['unserved'] and 0<=q['paxok']<=q['pax']
  q['pay']=q['km']+13.4*q['overtime']-8*q['cargo']
  q['bothpay']=q['km']+13.4*q['overtime']-8*q['both']
 def total(a,k):return math.fsum(q[k] for q in Q[a].values())
 def diff(a,b,k):return math.fsum(q[k]-Q[b][idx][k] for idx,q in Q[a].items())/960
 def pct(a,k,v):return f'{100*total(a,k)/total(a,v):.2f}'
 assert len(Q)==6
 for key,grp in Q.items():
  assert len(grp)==960 and grp.keys()==Q['f1'].keys()
  assert total(key,'demand')==629*30 and total(key,'base_n')==958*30
 for x in 'fl':
  a=x+'1';nums=[str(int(total(a,k)/30)) for k in ('trip','pax','unserved')]
  A.append([label(x),*nums,pct(a,'paxok','pax'),pct(a,'paxok','base_n'),pct(a,'overtime','trip')])
 for x,mode in zip('123',['仅载客','保序10分','重排20分']):
  a,b='f'+x,'l'+x
  ok,km,pay,both=[diff(a,b,k) for k in ['paxok','km','pay','bothpay']]
  B.append(['全车调整' if flex else '保留站序',mode,f'{ok:.3f}',f'{km:.3f}',f'{pay:.3f}',f'{both:.3f}',f'{pay/ok:.2f}'])
  for r in csv.DictReader((g/(pre+'intervals.csv')).open()):
   if r['comparison']==a+'-'+b and r['metric'] in ('paxok','km','pay','bothpay'):
    assert abs(diff(a,b,r['metric'])-float(r['mean']))<1e-8
 print('scene 96',flex,[(a,[(k,round(statistics.mean(row[k] for (s,j),row in Q[a].items() if s==96),4)) for k in ('pax','paxok','km','overtime')]) for a in ('l1','f1')])
for row in A+B:print(' | '.join(row))
(g/'tables.json').write_text(json.dumps([A,B],ensure_ascii=False))
