"""Run after stats.py with its original input files. No route solving."""
from pathlib import Path
import pandas as pd,numpy as np
from docx import Document
import sys
base=Path(__file__).resolve().parent
s=pd.read_csv(base/'summary.csv').set_index('key')
t=pd.read_csv(base/'balances.csv').query('cv>0 and reserve==0')
assert len(t)==5760
p=t.pivot(index=['scene','rep'],columns='arm',values=['cargo','both','paxok','overtime','km','full','timely'])
out=[]
for a,b in [('A3','A2'),('B3','B2'),('B2','B1'),('B3','B1')]:
 d=p.xs(a,level=1,axis=1)-p.xs(b,level=1,axis=1)
 assert np.allclose(d.full,d.cargo*8-d.km-13.4*d.overtime)
 assert np.allclose(d.timely,d.both*8-d.km-13.4*d.overtime)
 h=d.groupby(level=0).mean()
 assert len(h)==32
 h['pair']=a+'-'+b;out.append(h)
 print(a,b)
 for k in ['both','full','timely']:
  x=h[k];P=x[x>1e-6];N=x[x<-1e-6]
  print(k,len(P),len(N),32-len(P)-len(N),P.mean(),N.mean(),x.mean())
pd.concat(out).to_csv(base/'scene_pairs.csv')
for path in sys.argv[1:]:
 doc=Document(path)
 start,=[j for j,tb in enumerate(doc.tables) if '交付合计' in tb.rows[0].cells[1].text]
 n=0
 for z,(keys,fmt) in enumerate([('totalCargo totalOK cargo both','0033'),('tripPct eitherPct latePct p95','2222'),('dkm dduration full timely','3333'),('both tripPct full timely','3233')]):
  for r in doc.tables[start+z].rows[1:]:
   key=r.cells[0].text[:2]+('R' if z==3 else '')
   for c,k,g in zip(r.cells[1:],keys.split(),fmt):
    v=f'{s.loc[key,k]:.{g}f}'
    assert v==c.text.replace('−','-'),(key,c.text,k,v)
    n+=1
 assert n==88
 print(path,n)
