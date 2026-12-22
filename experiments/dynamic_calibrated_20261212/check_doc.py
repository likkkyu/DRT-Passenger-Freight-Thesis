from pathlib import Path
from docx import Document
from PIL import Image
from zipfile import ZipFile
import re,subprocess as sp,shutil
W=Path('/tmp/dyncal12')
P=Path(__file__).resolve().parents[2]/'deliverables/学位论文_20261209'
f=next(P.glob('*标定路时六组动态调度对照实验稿*.docx'));orig=next(P.glob('*模型核验与调度稳健性修订稿*.docx'))
assert ZipFile(f).testzip() is None
a,b=Document(f),Document(orig)
for pat in ['.//m:t/text()','.//w:instrText/text()']:
 assert a.element.xpath(pat)==b.element.xpath(pat)
assert len(a.sections)==len(b.sections)
assert len(a.inline_shapes)==len(b.inline_shapes)==6
def rows(t):return [[c.text for c in r.cells] for r in t.rows]
for x,y in zip(b.tables,list(a.tables[:55])+list(a.tables[60:])):assert rows(x)==rows(y)
assert [p.text for p in a.paragraphs if p.text.startswith('[')]==[p.text for p in b.paragraphs if p.text.startswith('[')]
pg=(W/'layout').read_text().split('\f')[:-1]
n=len(pg)
for j in range(5):
 page=pg[96+j]
 assert '表6-'+str(19+j) in re.sub(r'\s','',page)
 for row in rows(a.tables[55+j]):
  for v in row[1:]:
   if re.match('^[−0-9.]+$',v):assert v in page,(v,page)
print(n,len(a.tables),len(a.element.xpath('.//m:oMath')),len(a.inline_shapes))
# Render at 96 dpi, compare with the original at the same resolution.
for key,book in [('old',orig.with_suffix('.pdf')),('final',W/(f.stem+'.pdf'))]:
 sp.run(['pdftoppm','-r','96','-png',str(book),str(W/key)],check=True)
def page(k,i):return Image.open(W/(k+'-%03d.png'%i)).convert('L')
from PIL import ImageChops
changed=[]
for i in range(1,n+1):
 im=page('final',i);assert im.width>780 and im.height>1100
 box=im.point(lambda x:255 if x<140 else 0).getbbox()
 assert box and box[0]>12 and box[1]>12 and box[2]<im.width-12 and box[3]<im.height-12,(i,box)
 if i<=96 and ImageChops.difference(im,page('old',i)).getbbox():changed.append(i)
print('changed before new tables',changed)
for first,last,cols,sz,out in [(1,60,10,145,'first'),(61,n,9,155,'second'),(97,101,3,465,'extra'),(102,107,3,320,'summary')]:
 w,h=sz,int(sz*1.415)
 mont=Image.new('L',(w*cols,h*((last-first+cols)//cols)),231)
 for i in range(first,last+1):
  im=page('final',i);im.thumbnail((w-3,h-3))
  mont.paste(im,(((i-first)%cols)*w,((i-first)//cols)*h))
 mont.save(W/(out+'.jpg'),quality=93)
shutil.copyfile(W/(f.stem+'.pdf'),f.with_suffix('.pdf'))
