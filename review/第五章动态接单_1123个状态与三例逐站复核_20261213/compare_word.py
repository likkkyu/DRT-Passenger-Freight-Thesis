"""Usage: python3 compare_word.py pre.docx post.docx latest.docx. Requires python-docx."""
import csv,sys,hashlib
from pathlib import Path
from docx import Document
if not __debug__:raise RuntimeError('Enable assertions')
paths=[Path(f)for f in sys.argv[1:]]
assert len(paths)==3
with Path(__file__).with_name('word_ch6.csv').open(encoding='utf-8-sig') as f:table=list(csv.reader(f))[1:]
assert len(table)==88
for n,(p,pos)in enumerate(zip(paths,[56,63,63])):
 print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
 d=Document(p)
 values=[['6-'+str(20+i),row.cells[0].text.strip(),str(j),c.text.strip()]for i,t in enumerate(d.tables[pos:pos+4])for row in t.rows[1:]for j,c in enumerate(row.cells[1:],1)]
 assert values==[r[:3]+[r[3+n]]for r in table],p
assert all(len(set(r[3:]))==1 for r in table)
print('88 values agree across three drafts')
