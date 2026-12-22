"""Verify final package and its archived quantitative evidence."""
from pathlib import Path
import copy,csv,re,hashlib,sys,json,gzip
from collections import Counter
from zipfile import ZipFile
from docx import Document
from docx.oxml.ns import qn
from lxml import etree as et
here=Path(__file__).resolve().parent
dst=here.parents[1]/'deliverables/学位论文_20261209'
src=dst/'作者硕士学位论文_车辆接续与履约验证稿_20261219.docx'
master=dst/'作者硕士学位论文_固定车队与平峰运力共享稿_20261219.docx'
blind=dst/'硕士学位论文_固定车队与平峰运力共享_匿名预检稿_20261219.docx'
if len(sys.argv)>1:
 tmp=Path(sys.argv[1]);master=tmp/'ReadyFixed.docx';blind=tmp/'ReadyAnonFixed.docx'
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)=='a35abdaca9e421ec5e8c888a3cf68276ecb8946030b74bd8e36a6b2624bb8e94'
def values(name):
 with (here/name).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def xml(x):return et.tostring(x,method='c14n',exclusive=True)
def math(doc):return [xml(x) for x in doc._element.xpath('.//m:oMath')]
def text(x):return ''.join(t.text or '' for t in x.iter(qn('w:t'),qn('m:t')))
def refs(doc):return [text(p._p) for p in doc.paragraphs if re.match(r'^\[\d+\] ',text(p._p))]
def in_body(d):
 pars=[text(p._p) for p in d.paragraphs]
 return pars[next(i for i,s in enumerate(pars) if i>50 and s.startswith('第一章') and d.paragraphs[i]._p.xpath('./w:bookmarkStart')):next(i for i,s in enumerate(pars) if s.startswith('复核记录见 fleet_supply_'))+1]
def tbl(t):return [[c.text.replace(' ','').replace('−','-') for c in r.cells] for r in t.rows]
a,b,c=[Document(p)for p in (src,master,blind)]
assert len(math(a))==172 and len(math(b))==173 and Counter(math(a))<=Counter(math(b)) and math(b)==math(c)
assert len(refs(a))==38 and refs(a)==refs(b)==refs(c)
assert in_body(b)==in_body(c) and len(in_body(c))>800
assert len(b.tables)==len(c.tables)==100
for u,v in zip(b.tables,c.tables):
 assert text(u._tbl)==text(v._tbl) and len(u.rows)==len(v.rows)
 if xml(u._tbl)!=xml(v._tbl):assert u._tbl.xpath('.//w:instrText')
original={xml(r._tbl) for r in b.tables}
assert sum(1 for t in a.tables if xml(t._tbl) in original)==90
assert b._element.xpath('.//w:instrText/text()')==a._element.xpath('.//w:instrText/text()') and len(b._element.xpath('.//w:instrText'))==67
assert not c._element.xpath('.//w:instrText|.//w:commentReference|.//w:fldChar')
with ZipFile(src)as za, ZipFile(master)as zb,ZipFile(blind)as zc:
 assert zb.testzip() is None and zc.testzip() is None
 assert za.namelist()==zb.namelist() and all(za.read(n)==zb.read(n) for n in za.namelist() if n!='word/document.xml')
 assert not [n for n in zc.namelist() if 'comment' in n.lower() or 'customXml/' in n]
 assert len([n for n in zc.namelist() if n.startswith('word/media/')])==9
 blob=b''.join(zc.read(n) for n in zc.namelist() if n.endswith(('.xml','.rels'))).decode().lower()
 for term in ('zotero','researcher','浙江大学','作者','[学号已隐去]','zhejiang university','10335','keyu li','/users/'): assert term not in blob,term
for part,d,n in zip((here/'word_final.log').read_text().strip().split('\n\n'),[b,c],[48,47],strict=True):
 lines=part.splitlines();h=lines[0].split();assert h[2]==h[8] and h[4]=='100'
 actual={k:(pg,cache)for k,pg,cache in (l.split() for l in lines[1:] if not l.startswith('NAV '))}
 assert len(actual)==n
 for f in d._element.xpath('.//w:fldSimple'):
  key=f.get(qn('w:instr')).split()[1];assert actual[key]==(text(f),text(f))
 names=d._element.xpath('.//w:bookmarkStart/@w:name')
 assert len(set(names))==len(names)
 assert len([x for x in lines if x.startswith('NAV ')])==21 and set(actual)<=set(names)
 tabs=[l.split() for l in lines if l.startswith('NAV TABLE')]
 assert len(tabs)==7 and all(q[2]==q[3]for q in tabs)
 print('Word',h[2],'pages;',n,'matching PAGEREFs;',h[9])
print('Preserved all 172 previous equations and 67 Zotero fields on master, 38 visible references and 9 figures in both. Identical texts and all 100 tables, 173 OMMLs match. Anonymous XML clean.')
for doc in (b,c):
 for e in doc._element.xpath('.//m:oMath'):
  if text(e.getparent()).endswith('（6-6）'):
   assert text(e)=='S = (CA − CC) − (CB − CD)' and len(e.findall(qn('m:sSub')))==4
   break
 else:raise ValueError('formula')
 for name in ['6.5.10　','附录 L　','表5-3b　','表6-25h　','表6-25i　','表6-25j　','表 L-1　','表 L-2　','表 L-3　']:
  assert sum(p.text.startswith(name) for p in doc.paragraphs)==1,name
T={text(z._tbl.getprevious()).split('　')[0]:tbl(z)for z in b.tables}
lv={r['label']:r for r in values('levels.csv')}
ci={r['metric']:[float(r[x])for x in ['mean','lower95','upper95']] for r in values('intervals.csv')}
def show(v,n=3):return f'{float(v):.{n}f}'
def interval(k):
 x,l,r=ci[k]
 return show(x)+'\n［'+show(l)+'，'+show(r)+'］'
for j,k in enumerate('ABCD',1):
 g=lv[k]
 row=T['表6-25i'][j];assert row[0].startswith(k)
 assert row[1:]==[g['paxok'],show(g['served_pct'],2)+'%',show(g['coverage'],2)+'%',g['cargo']+'／'+g['both'],show(g['km_mean']),show(-float(g['pay_mean']))],row
 assert T['表 L-1'][j]==[k,g['own5'],g['ride'],g['depart_late']+'／'+g['connections'],g['depart_5'],g['overtime']+'／'+g['trip'],g['late_return'],show(g['duration_mean'])],k
for j,(key,k,delta) in enumerate([('pure','AC',None),('shared','BD','comp_pay'),('one_side','BC','BA_pay')],1):
 z=T['表6-25j'][j][1:]
 target=[show(ci[k+'_paxok'][0]),interval('cost_'+key+'_pay'),show(ci['unit_'+key+'_pay'][0]),interval(delta) if delta else '—']
 assert z==target,(z,target)
for j,suf in enumerate(['pay','dual','pay10'],1):
 assert T['表 L-3'][j][1:]==[show(ci['cost_pure_'+suf][0]),show(ci['cost_shared_'+suf][0]),interval('comp_'+suf),show(ci['unit_diff_'+suf][0])]
for j,y in enumerate(values('flows.csv')):assert y['done']=='1'
for j,cat in enumerate(['common_same','full_removed','full_retained','all'],1):
 ys=[r for r in values('flows.csv')if r['variant']=='B'and (cat=='all'or r['group']==cat)]
 both=sum(int(r['both'])for r in ys);shared=sum(int(r['shared'])for r in ys)
 combo=sum(int(r['both'])*int(r['shared'])for r in ys)
 assert T['表 L-2'][j][1:]==list(map(str,[len(ys),both,shared,combo,len(set((r['scene'],r['order'])for r in ys))]))
assert [list(map(int,r[1:]))for r in T['表5-3b'][1:]]==[[0,121,0,81,40,121,119,53],[68,109,14,134,29,177,174,109],[68,114,20,128,34,182,176,106]]
print('Checked chapter 5 roll-up, formula 6-6, Table 6-25i/j and Tables L-1 to L-3 against preserved data.')
print('SHA256',sha(master),sha(blind))
