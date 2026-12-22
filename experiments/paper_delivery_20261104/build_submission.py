"""Build the existing WTC manuscript from its evidence-populated Markdown."""
from pathlib import Path
from copy import deepcopy
from io import BytesIO
import argparse,hashlib,json,re,zipfile
from docx import Document
from docx.shared import Pt,Mm,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree

ROOT=Path(__file__).resolve().parents[2];W=ROOT/'wtc2027_zh';P=Path(__file__).resolve().parent
REF=Path('/Users/researcher/Downloads/论文全文中文模板 - 双栏.docx')

def check_current_evidence(text):
 """Final build cannot inherit the superseded soft-four experiment's green flag."""
 assert not re.search(r'【待|\[Quantitative results|\{\{',text), 'Hard4 manuscript still contains pending result placeholders'
 current=ROOT/'experiments/hard4_confirmation_20261106/confirmation_v1'
 assert (current/'analysis.json').exists(), 'Complete hard4 common comparison is required before final build'
 main=json.loads((current/'analysis.json').read_text())
 assert main['status']=='passed' and main['independent_common_instances']==32 and main['observed_final_plans']==352
 assert main['all_final_plans_hard_valid'] and main['unfulfilled']==0
 current2=ROOT/'experiments/neural_confirmation_20261107/confirmation_v1'
 assert (current2/'analysis.json').exists(), 'Complete frozen-v5 pipeline comparison is required before final build'
 second=json.loads((current2/'analysis.json').read_text())
 assert second['status']=='passed' and second['samples']==32 and second['fully_audited_plans']==480
 assert (current2/'exit_status.txt').read_text().strip()=='0'
 sensitivity=ROOT/'experiments/neural_sensitivity_20261107/window_v1'
 assert (sensitivity/'analysis.json').exists(), 'Complete current-v5 paired-window analysis is required before final build'
 sens=json.loads((sensitivity/'analysis.json').read_text())
 assert sens['status']=='passed' and sens['all_final_plans']==672 and sens['all_hard_valid'] and sens['unfulfilled']==0
 assert (sensitivity/'exit_status.txt').read_text().strip()=='0'
 baseplan=json.loads((current2/'plan.json').read_text());protocol=json.loads((sensitivity/'protocol.json').read_text())
 assert protocol['base_sha256']==baseplan['scenario_sha256']
 assert protocol['models']==[m for m in baseplan['models'] if m['policy']=='learned']
 assert protocol['physical_config']==baseplan['physical_config'] and protocol['normalization_profile']==baseplan['normalization_profile']
 for manifest in [current/'plan.json',current2/'plan.json',sensitivity/'protocol.json']:
  frozen=json.loads(manifest.read_text())
  for path,digest in frozen['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
 assert '4单作为构造目标' not in text and '4单为构造目标' not in text

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--source');ap.add_argument('--output');ap.add_argument('--layout-probe',action='store_true');args=ap.parse_args()
 source=Path(args.source) if args.source else W/'论文正文.md';text=source.read_text();assert '{{' not in text and '待补' not in text
 if not args.layout_probe:
  check_current_evidence(text)
  assert '独立测试运行中' not in text and '排版检查稿' not in text
 doc=Document(REF);body=doc._element.body;sects=[deepcopy(s._sectPr) for s in doc.sections]
 if 'Title' not in doc.styles:
  title=doc.styles.add_style('Title',WD_STYLE_TYPE.PARAGRAPH);title.base_style=doc.styles['Normal']
 for e in list(body):body.remove(e)
 body.append(deepcopy(sects[1]))
 def runfont(run,size=10.5,cn='宋体',bold=False):
  run.font.name='Times New Roman';run.font.size=Pt(size);run.font.bold=bold;run.font.color.rgb=RGBColor(0,0,0)
  rf=run._element.get_or_add_rPr().find(qn('w:rFonts'))
  if rf is None:rf=OxmlElement('w:rFonts');run._element.get_or_add_rPr().insert(0,rf)
  for name,value in [('eastAsia',cn),('ascii','Times New Roman'),('hAnsi','Times New Roman')]:rf.set(qn('w:'+name),value)
 def para(value='',size=10.5,cn='宋体',align=None,bold=False,indent=True,keep=False,style='Normal'):
  p=doc.add_paragraph(style=style);pf=p.paragraph_format;pf.space_before=Pt(0);pf.space_after=Pt(2);pf.line_spacing=1;pf.first_line_indent=Pt(21 if indent else 0);pf.keep_with_next=keep;pf.widow_control=True
  p.alignment=align if align is not None else WD_ALIGN_PARAGRAPH.JUSTIFY
  pp=p._p.get_or_add_pPr()
  for tag in ['w:numPr','w:pBdr']:
   old=pp.find(qn(tag))
   if old is not None:pp.remove(old)
  np=OxmlElement('w:numPr');ni=OxmlElement('w:numId');ni.set(qn('w:val'),'0');np.append(ni);pp.append(np)
  snap=OxmlElement('w:snapToGrid');snap.set(qn('w:val'),'0');pp.append(snap)
  cursor=0
  for match in re.finditer(r'(?<![A-Za-z])([A-Za-zℓτπΣ])_([a-zθ]+)(?![A-Za-z])',value):
   runfont(p.add_run(value[cursor:match.start()]),size,cn,bold)
   runfont(p.add_run(match[1]),size,cn,bold)
   sub=p.add_run(match[2]);runfont(sub,size,cn,bold);sub.font.subscript=True;cursor=match.end()
  runfont(p.add_run(value[cursor:]),size,cn,bold);return p
 def math_node(item):
  if isinstance(item,str):
   r=OxmlElement('m:r');t=OxmlElement('m:t');t.text=item;r.append(t);return r
  kind,*parts=item
  if kind in ('sub','sup'):
   node=OxmlElement('m:sSub' if kind=='sub' else 'm:sSup');base=OxmlElement('m:e');base.append(math_node(parts[0]));node.append(base);script=OxmlElement('m:sub' if kind=='sub' else 'm:sup');script.append(math_node(parts[1]));node.append(script);return node
  if kind in ('tilde','bar'):
   node=OxmlElement('m:acc');pr=OxmlElement('m:accPr');ch=OxmlElement('m:chr');ch.set(qn('m:val'),'̃' if kind=='tilde' else '̄');pr.append(ch);node.append(pr);base=OxmlElement('m:e');base.append(math_node(parts[0]));node.append(base);return node
  assert kind=='plain';r=math_node(parts[0]);pr=OxmlElement('m:rPr');sty=OxmlElement('m:sty');sty.set(qn('m:val'),'p');pr.append(sty);r.insert(0,pr);return r
 def table(lines,keep_after=False):
  cells=[[c.strip() for c in line.strip().strip('|').split('|')] for line in lines]
  cells=[r for r in cells if not all(re.fullmatch('[-: ]+',v) for v in r)]
  tb=doc.add_table(rows=0,cols=len(cells[0]));tb.autofit=False
  widths=[27,15,13,17] if cells[0][0]=='方法' and len(cells[0])==4 else [72/len(cells[0])]*len(cells[0])
  for col,width in zip(tb.columns,widths):col.width=Mm(width)
  for i,row in enumerate(cells):
   dst=tb.add_row()
   for c,v,width in zip(dst.cells,row,widths):
    c.width=Mm(width);p=c.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(2);p.paragraph_format.space_before=Pt(2)
    p.paragraph_format.keep_with_next=i<len(cells)-1 or keep_after
    runfont(p.add_run(v),8.5,bold=i==0)
    tcpr=c._tc.get_or_add_tcPr();margins=OxmlElement('w:tcMar')
    for side in ['left','right']:
     margin=OxmlElement('w:'+side);margin.set(qn('w:w'),'40');margin.set(qn('w:type'),'dxa');margins.append(margin)
    tcpr.append(margins);borders=OxmlElement('w:tcBorders')
    for edge in ['top','bottom','left','right']:
     e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single' if (i==0 and edge in ('top','bottom')) or (i==len(cells)-1 and edge=='bottom') else 'nil');e.set(qn('w:sz'),'8' if edge=='top' else '4');borders.append(e)
    tcpr.append(borders)
   cant=OxmlElement('w:cantSplit');dst._tr.get_or_add_trPr().append(cant)
   if i==0:flag=OxmlElement('w:tblHeader');dst._tr.get_or_add_trPr().append(flag)
  gap=para('',size=1,indent=False,keep=keep_after);gap.paragraph_format.line_spacing=Pt(1);gap.paragraph_format.space_after=Pt(0)
 lines=text.splitlines();i=0;body_started=False;figs=0;tables=0;equations=0
 while i<len(lines):
  line=lines[i].strip();i+=1
  if not line:continue
  if line.startswith('|'):
   group=[line]
   while i<len(lines) and lines[i].strip().startswith('|'):group.append(lines[i].strip());i+=1
   following=next((x.strip() for x in lines[i:] if x.strip()),'')
   table(group,keep_after=following.startswith('注：'));tables+=1;continue
  if line.startswith('# '):para(line[2:],22,'黑体',WD_ALIGN_PARAGRAPH.CENTER,True,False,style='Title');continue
  if line.startswith('## ') and not body_started and not line.startswith('## 0 '):
   para(line[3:],14,'宋体',WD_ALIGN_PARAGRAPH.CENTER,True,False);continue
  if line.startswith('## 0 '):
   p=para('',size=1,indent=False);p._p.get_or_add_pPr().append(deepcopy(sects[0]));body_started=True
  if line.startswith('## ') or line.startswith('### '):
   level=3 if line.startswith('### ') else 2;p=para(line[level+1:],12 if level==3 else 14,'黑体',WD_ALIGN_PARAGRAPH.LEFT,False,False,True);p.paragraph_format.space_before=Pt(5);continue
  if line.startswith('!['):
   m=re.fullmatch(r'!\[(.*?)\]\((.*?)\)',line);assert m,line
   p=para('',indent=False,align=WD_ALIGN_PARAGRAPH.CENTER,keep=True);p.add_run().add_picture(str(W/m[2]),width=Mm(71.5));para(m[1],9,align=WD_ALIGN_PARAGRAPH.CENTER,indent=False);figs+=1;continue
  if line.startswith('$$'):
   assert line==json.loads((P/'EQUATION_SOURCE.json').read_text())[equations], 'Equation source changed; update structural OMML explicitly'
   n=lambda sub:('sub','n',sub)
   specs=[[[n('s'),'+',n('r'),'+',n('u'),'=N']], [['J=',('tilde','E'),'+2.5(',('sub',('tilde','D'),'p'),'+',('sub',('tilde','D'),'c'),')+3',('tilde','V')],['+575',n('r'),'+750',n('u'),'+200T']], [['C=E+',('sub','D','p'),'+',('sub','D','c'),'+20K'],['+575',n('r'),'+750',n('u'),'+200T']], [['L=',('sup','B','−1'),('sub','∑','i'),'[',('sub','J','i'),'−',('plain','stopgrad'),'(',('bar','J'),')]',('sub','ℓ','i')]]]
   p=para('',indent=False,align=WD_ALIGN_PARAGRAPH.CENTER)
   for index,part in enumerate(specs[equations]):
    if index:p.add_run().add_break()
    om=OxmlElement('m:oMath')
    for item in part:om.append(math_node(item))
    p._p.append(om)
   runfont(p.add_run(f'  ({equations+1})'),10.5)
   equations+=1;continue
  if not body_started:
   center=line.startswith(('作者：','单位：','Author and affiliation:'))
   para(line,10.5,'楷体_GB2312' if line.startswith(('摘要：','关键词：')) else '宋体',WD_ALIGN_PARAGRAPH.CENTER if center else None,indent=False);continue
  para(line,9 if line.startswith(('[','注：','基金项目','通讯作者')) else 10.5,indent=not line.startswith(('[','表','注：','基金项目','通讯作者')),keep=line.startswith('表'))
 doc.core_properties.author='';doc.core_properties.last_modified_by='';doc.core_properties.title=text.splitlines()[0].removeprefix('# ')
 doc.core_properties.subject='';doc.core_properties.comments='';doc.core_properties.keywords=''
 core=doc.core_properties._element
 for child in list(core):
  if etree.QName(child).localname in ('created','modified','lastPrinted','revision'):core.remove(child)
 buffer=BytesIO();doc.save(buffer);generated=zipfile.ZipFile(buffer)
 dest=Path(args.output) if args.output else W/'WTC2027_客货协同调度_中文工作稿.docx';changed={'word/document.xml','word/_rels/document.xml.rels','[Content_Types].xml','word/styles.xml','docProps/core.xml'}
 with zipfile.ZipFile(REF) as original,zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as final:
  for name in original.namelist():
   data=generated.read(name) if name in changed else original.read(name)
   if name=='word/footnotes.xml':
    tree=etree.fromstring(data)
    for note in tree:
     if int(note.get(qn('w:id'),'0'))>0:
      for t in note.iter(qn('w:t')):t.text=''
    data=etree.tostring(tree,xml_declaration=True,encoding='UTF-8',standalone=True)
   final.writestr(name,data)
  for name in generated.namelist():
   if name not in original.namelist():final.writestr(name,generated.read(name))
 with zipfile.ZipFile(REF) as original,zipfile.ZipFile(dest) as final:
  retained=[name for name in original.namelist() if name not in changed|{'word/footnotes.xml'}]
  assert all(original.read(name)==final.read(name) for name in retained)
 audit=dict(template_sha256=hashlib.sha256(REF.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),figures=figs,tables=tables,equations=equations,retained_template_parts=retained,sections=len(Document(dest).sections),estimated_words=len(re.findall('[\u4e00-\u9fff]',text))+len(re.findall(r'[A-Za-z0-9]+(?:[.−–-][A-Za-z0-9]+)*',text)))
 (P/('layout_probe_build_audit.json' if args.layout_probe else 'docx_build_audit.json')).write_text(json.dumps(audit,ensure_ascii=False,indent=2));print(json.dumps(audit,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
