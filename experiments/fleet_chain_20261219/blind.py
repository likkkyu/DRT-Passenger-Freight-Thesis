"""Anonymise a degree-thesis review COPY while keeping visible citations and OMML.
Usage: python -B blind.py input.docx output.docx. Designed for this thesis template.
The output path must be new. No source package is overwritten.
"""
import io
import posixpath
import re
import sys
import zipfile
from pathlib import Path
from lxml import etree as ET
from docx import Document

def require(test, msg):
    if not test:
        raise ValueError(msg)

def dump(xml):
    return ET.tostring(xml, encoding="utf-8", xml_declaration=True, standalone=True)

def drop(el):
    el.getparent().remove(el)

def build(source, target):
    require(source.resolve()!=target.resolve() and not target.exists(),"Use a new output file.")
    with zipfile.ZipFile(source) as z:
        parts={name:z.read(name) for name in z.namelist() if not name.endswith("/")}
    doc="word/document.xml"
    root=ET.fromstring(parts[doc])
    ns=dict(root.nsmap)
    ns["a"]="http://schemas.openxmlformats.org/drawingml/2006/main"
    w=lambda local:"{"+ns["w"]+"}"+local
    xp=lambda node, path:node.xpath(path, namespaces=ns)
    visible=lambda node:"".join(xp(node,".//w:t/text()"))
    body=root.find(w("body"))
    p=body.findall(w("p"))
    require(visible(p[3])=="硕士专业学位论文" and "需求响应式公交" in visible(p[5])
            and visible(p[37]).replace("　","")=="摘要" and visible(p[43])=="Abstract"
            and visible(p[49]).replace("　","")=="目录" and visible(p[50]).startswith("致谢")
            and "ThesisH46" in "".join(xp(p[100],".//w:fldSimple/@w:instr"))
            and "ThesisH46" in xp(p[-9],".//w:bookmarkStart/@w:name")
            and "ThesisH0" in xp(p[101],".//w:bookmarkStart/@w:name"), "Unexpected thesis layout.")
    private=[visible(p[7]).replace("申请人姓名","").strip(),
             visible(p[12]).replace("所在学院","").strip(),
             visible(p[30]).split("研究生")[0]]
    private.extend(re.findall(r"\d{7,}",visible(p[1])))
    before_math=xp(root,"//m:oMath")
    formulas=[ET.tostring(x,method="c14n") for x in before_math]
    expected_body=[visible(el) for el in list(body)[body.index(p[101]):body.index(p[-9])]]
    require(not xp(root,"//w:ins|//w:del|//w:moveFrom|//w:moveTo|//w:altChunk"),"Resolve existing tracked changes first.")

    # Keep one centred title page, transfer the Roman section end to the appendix TOC row.
    cover=xp(p[34],"./w:pPr/w:sectPr")[0]
    p[6].find(w("pPr")).append(cover)
    for i, after in ((3,"1160"),(5,"440"),(6,"0")):
        xp(p[i],"./w:pPr/w:spacing")[0].set(w("after"),after)
    for x in xp(cover,"./w:vAlign|./w:footerReference[@w:type='first']"):
        drop(x)
    align=ET.Element(w("vAlign"),{w("val"):"center"})
    cover.insert(cover.index(cover.find(w("docGrid"))),align)
    for x in xp(p[37],"./w:pPr/w:pageBreakBefore"):
        x.set(w("val"),"0")
    for i, numeral in ((51,"I"),(52,"II")):
        xp(p[i],".//w:t")[-1].text=numeral
    roman=xp(p[100],"./w:pPr/w:sectPr")[0]
    p[99].find(w("pPr")).append(roman)
    num=roman.find(w("pgNumType"))
    num.set(w("fmt"),"upperRoman")
    num.set(w("start"),"1")
    for i in list(range(37))+[50,100]:
        if i not in (3,5,6):
            drop(p[i])

    # The last appendix section becomes the document's terminal section.
    appendix=xp(p[-10],"./w:pPr/w:sectPr")[0]
    for el in list(body)[body.index(p[-9]):]:
        drop(el)
    body.append(appendix)

    # This template uses complex Zotero fields and simple PAGEREF fields.
    codes=xp(root,"//w:instrText")
    require(codes and all((x.text or "").strip().startswith("ADDIN ZOTERO") for x in codes),
            "An unexpected complex field is present. Protect it before removing Zotero codes.")
    require(len(xp(root,"//w:fldChar"))==3*len(codes),"Unbalanced complex fields.")
    for x in xp(root,"//w:commentRangeStart|//w:commentRangeEnd|//w:commentReference|//w:instrText|//w:fldChar"):
        par=x.getparent()
        drop(x)
        if par.tag==w("r") and all(child.tag==w("rPr") for child in par):
            drop(par)
    for x in xp(root,"//w:lastRenderedPageBreak"):
        drop(x)
    parts[doc]=dump(root)

    # Prune comment, custom XML, thumbnail, unused artwork and section relationships.
    used={v for el in root.iter() for k,v in el.attrib.items() if ET.QName(k).namespace==ns["r"]}
    for name in list(parts):
        if name.startswith(("customXml/","word/comments","word/people","docProps/thumbnail","docProps/custom")):
            del parts[name]
    for relname, prefix in [("_rels/.rels",""),("word/_rels/document.xml.rels","word")]:
        rel=ET.fromstring(parts[relname])
        for edge in list(rel):
            require(edge.get("TargetMode")!="External","Check external relationship before sharing.")
            path=posixpath.normpath(posixpath.join(prefix,edge.get("Target"))).lstrip("/")
            if path not in parts or (edge.get("Type").split("/")[-1] in ("header","footer","image") and edge.get("Id") not in used):
                parts.pop(path,None)
                drop(edge)
        parts[relname]=dump(rel)
    types=ET.fromstring(parts["[Content_Types].xml"])
    for entry in list(types):
        if entry.get("PartName") and entry.get("PartName").lstrip("/") not in parts:
            drop(entry)
        elif entry.get("Extension") in ("jpeg","jpg") and not any(k.endswith("."+entry.get("Extension")) for k in parts):
            drop(entry)
    parts["[Content_Types].xml"]=dump(types)
    for name in list(parts):
        if not name.endswith(".xml") or name=="[Content_Types].xml":
            continue
        tree=ET.fromstring(parts[name])
        if name.startswith("docProps/"):
            tree.clear()
        if name.startswith("word/header"):
            for text in xp(tree,"//w:t"):
                if private[2] and private[2] in (text.text or ""):
                    text.text=text.text.replace(private[2]+"硕士学位论文","硕士专业学位论文")
        if name=="word/settings.xml":
            for node in xp(tree,"//w:rsids|//w:savePreviewPicture|//w:docVars|//w:attachedTemplate|//w:removePersonalInformation|//*[local-name()='docId']"):
                drop(node)
            tree.insert(1,ET.Element(w("removePersonalInformation")))
        for node in xp(tree,"//w:rsid"):
            drop(node)
        for node in tree.iter():
            for attr in list(node.attrib):
                key=ET.QName(attr).localname
                if key.startswith("rsid") or key in ("paraId","textId","anchorId","editId"):
                    del node.attrib[attr]
        parts[name]=dump(tree)

    # Structural and privacy checks, then read the finished package with python-docx.
    d=ET.fromstring(parts[doc])
    b=d.find(w("body"))
    sect=xp(d,"//w:sectPr")
    refs=[v.split()[1] for v in xp(d,"//w:fldSimple/@w:instr") if v.strip().startswith("PAGEREF")]
    bm=set(xp(d,"//w:bookmarkStart/@w:name"))
    require(len(refs)==47 and len(set(refs))==47 and set(refs)<=bm and not bm.intersection({"ThesisH45","ThesisH46"}),"TOC/anchor mismatch.")
    require(not xp(d,"//w:fldChar|//w:instrText|//w:commentReference|//w:commentRangeStart|//w:commentRangeEnd"),"Field or comment remnant.")
    head=xp(d,"//w:bookmarkStart[@w:name='ThesisH0']")[0].getparent()
    require(expected_body==[visible(el) for el in list(b)[b.index(head):-1]],"Visible chapter text changed.")
    require([ET.tostring(x,method="c14n") for x in xp(d,"//m:oMath")]==formulas,"OMML changed.")
    require(len(xp(d,"//a:blip/@r:embed"))==9 and sum(k.startswith("word/media/") for k in parts)==9,"Artwork mismatch.")
    require(len(sect)==11 and sect[-1] is b[-1] and sect[0].getparent().getparent() is b[2],"Section break mismatch.")
    require(sect[1].find(w("pgNumType")).get(w("fmt"))=="upperRoman" and sect[2].find(w("pgNumType")).get(w("start"))=="1","Page restart changed.")
    require(visible(b[3]).replace("　","")=="摘要" and not xp(b[3],".//w:pageBreakBefore[not(@w:val='0')]"),"First abstract break.")
    all_xml=" ".join(v.decode("utf8") for k,v in parts.items() if k.endswith((".xml",".rels")))
    require(not any(s and s in all_xml for s in private),"Identity remains in XML.")
    require(not re.search(r"zotero|customXml/|ThesisH4[56]\b|致谢|作者简历及|/Users/|ZJUI\b|Zhejiang University",all_xml,re.I),"Check residual identity or metadata.")
    with io.BytesIO() as tmp:
        with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for k,raw in parts.items():
                z.writestr(k,raw)
        data=tmp.getvalue()
    docx=Document(io.BytesIO(data))
    require(len(docx.inline_shapes)==9 and len(docx.sections)==11,"Package reopen check failed.")
    with target.open("xb") as f:
        f.write(data)
    print("Validated",len(docx.paragraphs),"paragraphs,",len(docx.tables),"tables,",len(formulas),
          "unchanged OMML,",len(refs),"TOC targets, 9 images, 11 sections,",len(codes),"Zotero field wrappers removed.")

if __name__=="__main__":
    require(len(sys.argv)==3,"Usage: python -B blind.py source.docx new-copy.docx")
    build(Path(sys.argv[1]),Path(sys.argv[2]))
