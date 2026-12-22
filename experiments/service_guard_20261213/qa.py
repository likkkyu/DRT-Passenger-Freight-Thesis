from pathlib import Path
import json,hashlib,zipfile,csv,re,subprocess,io
from PIL import Image,ImageDraw,ImageChops
from docx import Document
import pdfplumber
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209';w=Path('/tmp/ky_service13')
src=next(d.glob('李*运力边界*docx'));dst=next(w.glob('李*docx'))
for v in [src,src.with_suffix('.pdf'),dst,dst.with_suffix('.pdf')]:print(v.name,hashlib.sha256(v.read_bytes()).hexdigest())
a,b=map(Document,[src,dst])
assert len(a.tables)==73 and len(b.tables)==75
table=lambda t:[[c.text for c in r.cells] for r in t.rows]
for j,tab in enumerate(a.tables):assert table(tab)==table(b.tables[j+(j>=27)+(j>=35)]),j
assert table(b.tables[27])[1:]==[['整趟锁定','55','58','8','814.77','8150.26'],['保序插入','112','65','0','1202.33','8644.97'],['有界重排','112','66','4','1284.43','8674.08']]
assert [row[2:] for row in table(b.tables[36])[1:]]==[q.split() for q in ['0 53 235 169 167','0 0 229 165 162','0 0 229 165 162','7 53 246 173 168','3 0 231 170 168','0 0 230 170 168']]
for para in b.paragraphs:
 if re.match(r"^\d\.\d+\.\d+\s",para.text):assert para.style.name=='Heading 3'
print('Tables, heading hierarchy verified')
for q in ['.//m:t/text()','.//w:instrText/text()','.//w:fldSimple/@w:instr','.//w:bookmarkStart/@w:name']:
 x,y=[obj.element.xpath(q) for obj in [a,b]]
 print(q,len(x),len(y));assert x==y
for q in ['.//m:oMath','.//w:drawing','.//w:sectPr','.//w:fldSimple','.//w:fldChar[@w:fldCharType="begin"]','.//w:fldChar[@w:fldCharType="end"]']:
 x,y=[len(obj.element.xpath(q)) for obj in [a,b]];print(q,x,y);assert x==y
bib=lambda x:[p.text for p in x.paragraphs if p.text=='参考文献' or re.match(r'^\[\d+\]',p.text)]
assert bib(a)==bib(b)
with zipfile.ZipFile(src) as z,zipfile.ZipFile(dst) as zz:
 assert not zz.testzip()
 for k in z.namelist():
  if k.startswith('word/media/'):assert z.read(k)==zz.read(k)
refs=[json.loads(k[k.index('{'):]) for k in b.element.xpath('.//w:instrText/text()') if 'CSL_CITATION' in k]
assert len(refs)==37 and len({c['uris'][0] for r in refs for c in r['citationItems']})==35
print('Zotero records and bibliography unchanged')
pages=(w/'layout').read_text().split('\f')[:-1]
assert len(pages)==133
for k in ['5.4.5','5.5.6','表5-3a','表5-12','7.1.2','7.2.2','5.6本章小结','6.7本章小结','6.5.5','6.5.9','参考文献','附录B','作者简历']:
 print(k,[j+1 for j,u in enumerate(pages) if k in re.sub(r'\s','',u)])
with pdfplumber.open(dst.with_suffix('.pdf')) as pdf:
 assert len(pdf.pages)==133
 for j,p in enumerate(pdf.pages,1):
  bounds=[(c['x0'],c['x1'],c['top'],c['bottom']) for c in p.chars if c['text'].strip()]
  assert all(0<=x<=x1<=p.width and 0<=y<=y1<=p.height for x,x1,y,y1 in bounds),j
  assert not any(c['text'] in ['\ufffd','□'] for c in p.chars),j
  assert all(u['x0']>=0 and u['x1']<=p.width for u in p.images)
  p.flush_cache()
print('all PDF character bounds and image widths passed')
if not (w/'old-130.png').exists():subprocess.run(['pdftoppm','-r','75','-png',str(src.with_suffix('.pdf')),str(w/'old')],check=True)
changes=[]
for j in range(1,len(pages)+1):
 if j in [61,70,71]:changes.append(j);continue
 prev=j-(j>61)-2*(j>71)
 with Image.open(w/f'old-{prev:03}.png') as x,Image.open(w/f'page-{j:03}.png') as y:
  diff=ImageChops.difference(x,y).crop((0,0,x.width,x.height-57))
  if diff.getbbox():changes.append(j)
print('changed pages ignoring page numbers',changes)

for i in range(0,len(pages),35):
 im=Image.new('RGB',(7*193,5*283),'#dbdbdb');dr=ImageDraw.Draw(im)
 for j in range(i,min(len(pages),i+35)):
  with Image.open(w/f'page-{j+1:03}.png') as t:
   t.thumbnail((188,264));x=(j-i)%7*193;y=(j-i)//7*283;im.paste(t,(x,y));dr.text((x+77,y+265),str(j+1),fill='red' if j+1 in changes else 'black')
 im.save(w/f'grid{i//35+1}.png')
