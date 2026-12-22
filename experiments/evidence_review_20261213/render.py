from pathlib import Path
from docx import Document
import subprocess as sp,os,re
tmp=Path('/tmp/ky_evidence13');folder=Path(__file__).resolve().parent;file=next(tmp.glob('李*.docx'));pdf=file.with_suffix('.pdf')
def render():
 sp.run(['soffice','-env:UserInstallation=file:///tmp/ky_evidence13/lo','--headless','--convert-to','pdf','--outdir',str(tmp),str(file)],env=dict(os.environ,FONTCONFIG_FILE=str(folder.parent/'dynamic_calibrated_20261212/fonts.conf')),check=True,stdout=sp.DEVNULL)
 sp.run(['pdftotext','-layout',str(pdf),str(tmp/'layout')],check=True)
 return (tmp/'layout').read_text().split('\f')[:-1]
norm=lambda s:re.sub(r'\s','',s)
pg=render();print(len(pg),[norm(t)[:14] for t in pg[:10]])
doc=Document(file)
def scan(pg):
 toc={norm(t):n for t,n in re.findall(r'^([^\n]*?)\.{3,} *(\d+) *$',pg[6]+pg[7],re.M)}
 print('toc',len(toc),'sparse',[(i+1,len(norm(t)),norm(t)[:28]) for i,t in enumerate(pg) if len(norm(t))<118])
 for p in doc.paragraphs:
  if p._p.xpath('.//w:fldSimple'):
   k=norm(p.text);assert k in toc,(k,toc)
   assert k in norm(pg[int(toc[k])+7]),k
   p._p.xpath('.//w:fldSimple//w:t')[0].text=toc[k]
 assert len(toc)==48
 return toc
t=scan(pg);doc.save(file);pg=render();assert scan(pg)==t
assert all(t.strip().endswith(str(n)) for n,t in enumerate(pg[8:],1))
assert not any('¿' in t or 'Error:' in t for t in pg)
