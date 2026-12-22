import subprocess as sp,sys,os,re
from pathlib import Path
from docx import Document
from collections import Counter
folder=Path('/tmp/dyncal12')
sp.run([sys.executable,str(Path('experiments/dynamic_calibrated_20261212/write_word.py'))],check=True)
file=next(Path('deliverables').glob('学*/*标定路时六组动态调度对照实验稿*.docx'))
pdf=folder/(file.stem+'.pdf')
def render():
 sp.run(['soffice','-env:UserInstallation=file:///tmp/dyncal12/lo','--headless','--convert-to','pdf','--outdir',str(folder),str(file)],check=True,env=dict(os.environ,FONTCONFIG_FILE=str(Path(__file__).with_name('fonts.conf').resolve())),stdout=sp.DEVNULL)
 sp.run(['pdftotext','-layout',str(pdf),str(folder/'layout')],check=True)
 return (folder/'layout').read_text().split('\f')[:-1]

pg=render()
norm=lambda t:re.sub(r'\s','',t)
toc={norm(t):n for t,n in re.findall(r'^([^\n]*?)\.{3,} *(\d+) *$',pg[6]+pg[7],re.M)}
print(len(pg),len(toc),[t.strip()[:28] for t in pg[:10]])
d=Document(file)
for p in d.paragraphs:
 if p._p.xpath('.//w:fldSimple'):
  k=norm(p.text);assert k in toc,k
  p._p.xpath('.//w:fldSimple//w:t')[0].text=toc[k]
  assert k in norm(pg[int(toc[k])+7]),(k,toc[k])
assert len(toc)==47
assert len(d.tables)==61 and len(d.element.xpath('.//m:oMath'))==158
old=Document(next(file.parent.glob('*模型核验与调度稳健性修订稿*.docx')))
assert Counter(old.element.xpath('.//w:instrText/text()'))==Counter(d.element.xpath('.//w:instrText/text()'))
assert all('浙江大学硕士学位论文' not in t for t in pg[:3])
assert all(t.strip().endswith(str(n)) for n,t in enumerate(pg[8:],1))
assert not any('¿' in t or 'Error:' in t for t in pg)
d.save(file)
assert pg==render()
sp.run(['pdftoppm','-scale-to','220','-jpeg',str(pdf),str(folder/'v')],check=True)
