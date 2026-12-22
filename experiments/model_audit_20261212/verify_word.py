from pathlib import Path
import zipfile,re
from docx import Document
from PIL import Image
p=Path('/tmp/audit12')
f=next(Path('../../deliverables').glob('学*/*模型核验与调度稳健性修订稿*.docx'))
a=Document(f);b=Document(next(f.parent.glob('*标定路时重编与承货实验稿*.docx')))
assert zipfile.ZipFile(f).testzip()==None
for pat in ['.//m:t/text()','.//w:instrText/text()']:
 assert a.element.xpath(pat)==b.element.xpath(pat)
assert len(a.sections)==len(b.sections)
assert [r.text for r in a.paragraphs if r.text.startswith('[')]==[r.text for r in b.paragraphs if r.text.startswith('[')]
def rows(t):return [[c.text for c in r.cells] for r in t.rows]
k=0
for j,t in enumerate(b.tables):
 while rows(a.tables[k])[0]!=rows(t)[0]:k+=1
 if j not in (2,6):assert rows(t)==rows(a.tables[k]),(j,k)
 k+=1
pg=(p/'layout').read_text().split('\f')[:-1]
print(len(pg),len(a.tables),len(a.element.xpath('.//m:oMath')),len(a.inline_shapes),len(b.inline_shapes))
assert len(a.inline_shapes)==len(b.inline_shapes)
all=Image.new('RGB',(10*126,((len(pg)+9)//10)*174),'#ddd')
for j,page in enumerate(pg):
 im=Image.open(p/('v-%03d.jpg'%(j+1)))
 all.paste(im,((j%10)*126,(j//10)*174))
 keys=[k for k in ['单笔插入与顺序','候选检查次序','车辆检查次序','在途分布与','未计入公里','2 608','双窗达标付费','6.47','14.575','3.156','17.07','试插量','362 笔','模型核验'] if k.replace(' ','') in re.sub(r'\s','',page)]
 if keys or len(page.strip())<100:print(j+1,j-7,len(page),keys)
all.save(p/'view.jpg',quality=92)
refs=[int(m[1]) for v in a.paragraphs if (m:=re.match(r'^\[(\d+)\] ',v.text))]
print('numbered references',len(refs))
assert refs==list(range(1,32))
