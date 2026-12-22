from docx import Document
from pathlib import Path
import json,re,csv
g=Path(__file__).resolve().parent
d=Document(next((g.parents[1]/'deliverables/学位论文_20261209').glob('李*动态运力*docx')))
z={a[0]:a[1:] for a in json.loads((g/'zotero.json').read_text())}
bib={int(m[1]):p.text for p in d.paragraphs if (m:=re.match(r'^\[(\d+)\]',p.text))}
data={};n=0
for i,p in enumerate(d.paragraphs):
 for a in p._p.xpath('.//w:instrText/text()'):
  if 'CSL_CITATION' not in a:continue
  j=json.loads(a[a.index('{'):]);n+=1
  ids=list(map(int,re.findall(r'\d+',j['properties']['plainCitation'])))
  assert len(ids)==len(j['citationItems'])
  for k,v in zip(ids,j['citationItems']):
   key,title,doi,atts=z[v['id']];x=v['itemData']
   assert key==v['uris'][0].split('/')[-1] and key==data.setdefault(k,[key])[0]
   labels=(x.get('title')==title,doi.lower()==x.get('DOI','').lower(),title.lower() in bib[k].lower(),doi.lower() in bib[k].lower())
   if not all(labels): print(k,labels,x.get('title'),title,doi,x.get('DOI'),bib[k][:120])
   row=[key,title,doi,atts,*labels]
   if len(data[k])==1:data[k]=row+[[]]
   assert row==data[k][:-1];data[k][-1].append(i)
assert n==37 and len(z)==len(bib)==len(data)==35
print('35 items 37 fields',sum(bool(v[3]) for v in data.values()),'with attachments')
with (g/'citations.csv').open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('编号 Zotero键 题名 DOI 附件数 域题名一致 域DOI一致含双空 书目包含原题名 书目含DOI或无DOI 原稿段落索引从零起'.split())
 for k,v in sorted(data.items()):w.writerow([k]+v)
