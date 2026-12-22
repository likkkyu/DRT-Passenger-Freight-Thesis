from pathlib import Path
import hashlib,json,sys
from docx import Document
here=Path(__file__).resolve().parent
file,=(here.parents[1]/'deliverables/学位论文_20261209').glob('*绪论综述扩充与模型衔接稿*docx')
doc=Document(file)
tables=[[[c.text.strip() for c in r.cells] for r in t.rows] for t in doc.tables[15:27]]
assert len(tables)==12 and tables[0][0][0].startswith('限额项目') and '可承货场景' in tables[-1][0][1]
with (here/sys.argv[1]).open('x') as f:
    json.dump(dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest(),tables=tables),f,ensure_ascii=False,indent=1)
