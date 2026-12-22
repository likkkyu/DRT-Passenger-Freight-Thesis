"""Check values from Word tables 4-1, 4-9 against the supplementary trial."""
from pathlib import Path
import csv,sys
from docx import Document
base=Path(__file__).resolve().parent
def run(word):
 d=Document(word)
 z={(r['key'],r['fixed']):r for r in csv.DictReader((base/'results/summary.csv').open(encoding='utf-8-sig'))}
 t=d.tables[10];n=0
 assert len(t.rows)==9
 for r in t.rows[1:]:
  group,limit=r.cells[0].text.split()
  assert group in ('上车','在途')
  k=limit+'_999' if group=='上车' else '999_'+limit
  for f,j in [('0',1),('1',4)]:
   u=z[k,f]
   assert r.cells[j].text==u['done']+'／'+u['ok']
   for a,m in enumerate(['delay','ride'],1):assert r.cells[j+a].text==f"{float(u[m]):.3f}"
   n+=4
 assert len(d.tables[20].rows)==9
 for r in d.tables[20].rows[1:]:
  p=[c.text for c in r.cells]
  if not p[1].startswith('按首站'):continue
  f={'按首站、允许增车':'0','按首站、禁止增车':'1'}[p[1]]
  u=z[p[0]+'_'+p[0],f];assert p[2:]==[u['done']+'／'+u['ok'],u['shared'],u['early'],u['late']]
  n+=5
 assert n==84
 print('Table 4-1 and first-stop departure rows of Table 4-9:',n,'verified')
if __name__=='__main__':
 assert sys.argv[1:]
 for f in sys.argv[1:]:run(f)
