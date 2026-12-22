from docx import Document
from pathlib import Path
import json,hashlib
d=Path(__file__).resolve().parent
f,=(d.parents[1]/'deliverables/学位论文_20261209').glob('*绪论综述扩充与模型衔接稿*docx')
doc=Document(f)
tables=[[[c.text.strip() for c in r.cells]for r in t.rows]for t in doc.tables[6:8]]
assert [len(t) for t in tables]==[4,5] and tables[0][1][0]=='最近可行' and tables[1][1][0]=='神经构造'
with (d/'word.json').open('x') as h:json.dump(dict(sha=hashlib.sha256(f.read_bytes()).hexdigest(),tables=tables),h,ensure_ascii=False,indent=1)
