"""Encode the declared Chinese font explicitly for portable Office rendering."""
from pathlib import Path
import zipfile
from lxml import etree as E
p=Path('candidate.pptx')
ns='http://schemas.openxmlformats.org/drawingml/2006/main'
with zipfile.ZipFile(p) as z: parts={i.filename:(i,z.read(i.filename)) for i in z.infolist()}
for name,(info,data) in list(parts.items()):
    if not name.endswith('.xml') or not name.startswith('ppt/') or name=='ppt/slides/slide1.xml':
        continue
    root=E.fromstring(data)
    changed=False
    for node in root.iter():
        if node.tag not in [f'{{{ns}}}rPr',f'{{{ns}}}defRPr',f'{{{ns}}}endParaRPr']:
            continue
        for tag in ['latin','ea']:
            child=node.find(f'{{{ns}}}{tag}')
            if child is None:
                child=E.SubElement(node,f'{{{ns}}}{tag}')
            child.set('typeface','PingFang SC')
        changed=True
    if changed:parts[name]=(info,E.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True))
with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for info,data in parts.values():z.writestr(info,data)
