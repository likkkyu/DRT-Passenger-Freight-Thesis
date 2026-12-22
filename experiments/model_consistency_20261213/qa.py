from pathlib import Path
import json,hashlib,zipfile,csv,re,subprocess,io
from PIL import Image,ImageDraw,ImageChops
from docx import Document
import pdfplumber
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209';w=Path('/tmp/ky_model13')
src=next(d.glob('李*排班*docx'));dst=next(w.glob('李*docx'));old=next(d.glob('李*标定路时六组*docx'))
for v in [old,src,src.with_suffix('.pdf'),dst,dst.with_suffix('.pdf')]:print(v.name,hashlib.sha256(v.read_bytes()).hexdigest())
a,b,c=map(Document,[src,dst,old])
assert len(a.tables)==71 and len(b.tables)==73
table=lambda t:[[c.text for c in r.cells] for r in t.rows]
for j,tab in enumerate(a.tables):assert table(tab)==table(b.tables[j+(j>=21)])
assert table(b.tables[21])[1:]==[['0','10','14／14','17／17','7','3'],['5','13','23／22','25／24','11','2']]
for t,v in zip(table(b.tables[-1])[1:],csv.DictReader((g/'joint6.csv').open()),strict=True):
 assert t==[v[x] for x in ['arm','affected','no_more_ov_but_affected','pos','pos_bad']]+[v['posT']+'／'+v['posT_bad']]
with zipfile.ZipFile(next(d.glob('六组动态调度*zip'))) as z:
 ref={r['key']:r for r in csv.DictReader(io.StringIO(z.read('experiments/dynamic_calibrated_20261212/summary.csv').decode()))}
checked=0
for n,fields in enumerate([('totalCargo','totalOK','cargo','both'),('tripPct','eitherPct','latePct','p95'),('dkm','dduration','full','timely'),('both','tripPct','full','timely')]):
 values=table(b.tables[61+n])
 for r in values[1:]:
  key=r[0].split()[0]+('R' if n==3 else '')
  for col,v in zip(fields,r[1:],strict=True):
   prec=len(v.split('.')[1]) if '.' in v else 0
   assert abs(float(v.replace('−','-'))-float(ref[key][col]))<=.5000001*10**(-prec),(key,col,v)
   checked+=1
 print(n+20,'old and new numeric fields match',all(x[1:]==y[1:] for x,y in zip(table(c.tables[56+n])[1:],values[1:],strict=True)))
assert checked==88
print('all 88 displayed values verified')
for q in ['.//m:t/text()','.//w:instrText/text()','.//w:fldSimple/@w:instr','.//w:bookmarkStart/@w:name']:
 x,y=[obj.element.xpath(q) for obj in [a,b]]
 if q.startswith('.//m:'):
  assert x.count('⌀')==1
  x[x.index('⌀')]='∅'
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
assert len(pages)==130
for k in ['3.5','4.5.7','表4-10','表 E-1','5.6本章小结','6.7本章小结','6.5.5','6.5.9','参考文献','附录B','作者简历']:
 print(k,[j+1 for j,u in enumerate(pages) if k in re.sub(r'\s','',u)])
with pdfplumber.open(dst.with_suffix('.pdf')) as pdf:
 assert len(pdf.pages)==130
 for j,p in enumerate(pdf.pages,1):
  bounds=[(c['x0'],c['x1'],c['top'],c['bottom']) for c in p.chars if c['text'].strip()]
  assert all(0<=x<=x1<=p.width and 0<=y<=y1<=p.height for x,x1,y,y1 in bounds),j
  assert not any(c['text'] in ['\ufffd','□'] for c in p.chars),j
  assert all(u['x0']>=0 and u['x1']<=p.width for u in p.images)
  p.flush_cache()
print('all PDF character bounds and image widths passed')
for j,u in enumerate(pages):
 if any(k in re.sub(r'\s','',u) for k in ['表E-1','6.5.6','6.5.7','6.5.8','7.1.1','式（3-7）仍按','保留车次数量、']):print(j+1,re.sub(r'\s','',u)[:42])
if not (w/'old-128.png').exists():subprocess.run(['pdftoppm','-r','76','-png',str(src.with_suffix('.pdf')),str(w/'old')],check=True)
changes=[]
for j in range(1,len(pages)+1):
 if j in [51,129]:changes.append(j);continue
 prev=j-(j>51)-(j>129)
 with Image.open(w/f'old-{prev:03}.png') as x,Image.open(w/f'page-{j:03}.png') as y:
  diff=ImageChops.difference(x,y).crop((0,0,x.width,x.height-57))
  if diff.getbbox():changes.append(j)
print('changed pages ignoring page numbers',changes)
for i in range(0,len(changes),12):
 im=Image.new('RGB',(4*295,3*430),'#dbdbdb');dr=ImageDraw.Draw(im)
 for j,n in enumerate(changes[i:i+12]):
  with Image.open(w/f'page-{n:03}.png') as t:
   t.thumbnail((290,410));x=j%4*295;y=j//4*430;im.paste(t,(x,y));dr.text((x+110,y+412),str(n),fill='black')
 im.save(w/f'grid{i//12+1}.png')
