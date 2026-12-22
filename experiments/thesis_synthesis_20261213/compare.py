from pathlib import Path
import csv,json,hashlib
from docx import Document
g=Path(__file__).resolve().parent
d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_synth13')
books=[next(x.glob('李*'+k+'*docx')) for x,k in [(d,'标定路时六'),(d,'乘客到站'),(w,'研究评述')]]
for k in ['summary.csv','contrasts.csv','runs.csv','ride.csv','stats.py']:
 f=g/'replay'/k
 assert f.read_bytes()==(g.parent/'dynamic_calibrated_20261212'/k).read_bytes()
 print(k,hashlib.sha256(f.read_bytes()).hexdigest())
r={v['key']:v for v in csv.DictReader((g/'replay/summary.csv').open())}
seq=['A1','A2','A3','B1','B2','B3']
metrics=[['totalCargo','totalOK','cargo','both'],['tripPct','eitherPct','latePct','p95'],['dkm','dduration','full','timely'],['both','tripPct','full','timely']]
digits=[[0,0,3,3],[2,2,2,2],[3]*4,[3,2,3,3]]
with (g/'六组对照逐项复核.csv').open('w',encoding='utf-8-sig') as f:
 out=csv.writer(f);out.writerow(['表','方案','指标','未取整值','迁移前','上轮稿','本稿'])
 docs=list(map(Document,books));n=0
 for i,ind in enumerate(metrics):
  for j,a in enumerate(seq if i!=3 else ['A2R','A3R','B2R','B3R']):
   for u,k in enumerate(ind):
    v=float(r[a][k]);q=[x.tables[idx+i].cell(j+1,u+1).text.replace('−','-').replace(' ','') for x,idx in zip(docs,[56,63,63])]
    assert all(abs(float(z)-v)<0.50001*10**-digits[i][u] for z in q),(i,j,k,v,q)
    n+=1;out.writerow(['6-'+str(20+i),a,k,v,*q])
 print('matched',n);assert n==88
c={ (v['pair'],v['metric']):v for v in csv.DictReader((g/'replay/contrasts.csv').open()) }
assert len(c)==748
for key in [('B3-B2','both'),('B3-B2','cargo'),('interaction','cargo'),('interaction','both'),('B2-A2','net'),('B2-A2','full')]:
 print(c[key])
with (g/'excerpt.md').open('w') as f:
 f.write('# 六组试验的三次成稿摘录\n\n依次为迁移前、上轮稿和本轮稿。下列段落从文件直接提取，编号为从零起的 Word 段落索引。\n')
 for topic,filters in [('货量',('110 笔','达标量净减 24','其中 86 笔')),('收支',('18.97 元',)*3),('预留',('3.713 元',)*3)]:
  f.write('\n## '+topic+'\n')
  for book,doc,t in zip(books,docs,filters):
   j,p=next((j,p) for j,p in enumerate(doc.paragraphs) if j>500 and t in p.text)
   f.write('\n**'+book.name+'**　段落 '+str(j)+'\n\n> '+p.text+'\n')
