from pathlib import Path
from docx import Document
from PIL import Image,ImageDraw
import json,hashlib,zipfile,re
base=Path(__file__).resolve().parent
D=base.parents[1]/'deliverables/学位论文_20261209'
tmp=Path('/tmp/degreeKY12')
f=next(tmp.glob('李*.docx'))
src=next(D.glob('李*六组*docx'));a=Document(src);b=Document(f)
for q in ['.//w:instrText/text()','.//m:t/text()','.//w:drawing','.//m:oMath','.//w:sectPr','.//w:fldSimple']:
 x,y=[doc.element.xpath(q) for doc in [a,b]]
 print(q,len(x),len(y))
 assert len(x)+(3 if q=='.//w:drawing' else 0)==len(y)
 if q.endswith('text()'):assert x==y
x=b.element.xpath('.//w:instrText/text()')
print('Zotero fields',sum('ZOTERO' in s for s in x),sum('CSL_CITATION' in s for s in x))
def tables(doc):return [[[c.text for c in r.cells] for r in t.rows] for t in doc.tables]
orig=tables(a);new=tables(b)
assert len(orig)==61 and len(new)==67
it=iter(new)
for o in orig:assert o in it
print('tables retained',len(orig),'total',len(new))
for s in [src,src.with_suffix('.pdf'),next(D.glob('六组动态调度*zip')),f,f.with_suffix('.pdf')]:
 print(s.name,hashlib.sha256(s.read_bytes()).hexdigest())
 if s.suffix in ('.zip','.docx'):
  with zipfile.ZipFile(s) as z:assert not z.testzip()
pages=(tmp/'layout').read_text().split('\f')[:-1]
for i in range(0,len(pages),63):
 im=Image.new('RGB',(9*145,7*214),'#dcdcdc');dr=ImageDraw.Draw(im)
 for j in range(i,min(len(pages),i+63)):
  with Image.open(tmp/f'page-{j+1:03}.png') as t:
   t.thumbnail((140,198));x=(j-i)%9*145;y=(j-i)//9*214;im.paste(t,(x,y));dr.text((x+55,y+198),str(j+1),fill='black')
 im.save(tmp/f'grid{i//63+1}.png')
print('pages',len(pages))
for k in ['表2-1','表4-8','表5-1b','6.5.5','6.5.10','6.5.11','6.6本章小结','7.1.3','参考文献','作者简历']:
 print(k,[j+1 for j,t in enumerate(pages) if k in re.sub(r'\s','',t)])
