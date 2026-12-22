"""Use measured adjusted page numbers in Word. Do not edit fields, headings or bibliography."""
from pathlib import Path
import copy,re,sys
from zipfile import ZipFile
from docx import Document
root=Path(__file__).parent
tmp=Path(sys.argv[1])
logs=(root/'word_initial.log').read_text().strip().split('\n\n')
def correct(log,stem,n):
 lines=log.strip().splitlines();header=lines[0].split()
 assert header[0]==stem+'.docx' and header[2]==header[8] and header[4]=='100'
 actual={a:(b,c) for a,b,c in (l.split() for l in lines[1:] if l and not l.startswith('NAV '))}
 assert len(actual)==n
 inp=tmp/(stem+'.docx');out=tmp/(stem+'Fixed.docx')
 z=ZipFile(inp);xml=z.read('word/document.xml')
 changes=[]
 def upd(q):
  x=q.group(0);name=q[1].decode();a,b=actual[name]
  assert b.encode()==q[2]
  if a!=b:changes.append((name,b,a))
  return x[:q.start(2)-q.start()]+a.encode()+x[q.end(2)-q.start():]
 reg=rb'<w:fldSimple w:instr=" PAGEREF ([A-Za-z0-9]+) [^"]*">(?:(?!</w:fldSimple>).)*?<w:t>([0-9]+)</w:t>'
 new,count=re.subn(reg,upd,xml,flags=re.S)
 assert count==n and re.sub(reg,b'',new,flags=re.S)==re.sub(reg,b'',xml,flags=re.S)
 with ZipFile(out,'w')as zz:
  for m in z.infolist():
   body=new if m.filename=='word/document.xml' else z.read(m.filename)
   zz.writestr(copy.copy(m),body)
 with ZipFile(out)as zz:
  assert zz.testzip() is None
  assert all(z.read(a)==zz.read(a)for a in z.namelist()if a!='word/document.xml')
 print(stem,count,'references;',len(changes),'cached pages changed;',len(Document(out).tables),'tables')
correct(logs[0],'Ready',48);correct(logs[1],'ReadyAnon',47)
