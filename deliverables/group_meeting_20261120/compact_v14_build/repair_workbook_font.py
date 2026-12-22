from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import io
from copy import copy
from openpyxl import load_workbook
p=Path(__file__).resolve().parent.parent/'组会汇报_二十页学术精简版_20261201_v14.pptx'
with ZipFile(p) as z:parts={n:z.read(n) for n in z.namelist()}
for n,data in list(parts.items()):
 if n.endswith('.xlsx'):
  w=load_workbook(io.BytesIO(data))
  for s in w:
   for row in s:
    for c in row:
     if c.value is not None:
      f=copy(c.font);f.name='PingFang SC';f.scheme=None;c.font=f
  o=io.BytesIO();w.save(o);parts[n]=o.getvalue()
with ZipFile(p,'w',ZIP_DEFLATED) as z:
 for n,data in parts.items():z.writestr(n,data)
