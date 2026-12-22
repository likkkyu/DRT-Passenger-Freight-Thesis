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
src=dst/'作者硕士学位论文_本机Word目录校正副本_20261219.docx'
master=dst/'作者硕士学位论文_车辆接续与履约验证稿_20261219.docx'
blind=dst/'硕士学位论文_车辆接续与履约验证_匿名预检稿_20261219.docx'
if len(sys.argv)>1:
 tmp=Path(sys.argv[1]);master=tmp/'ReadyFixed.docx';blind=tmp/'ReadyAnonFixed.docx'
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)=='46445a2b6f70c0b52ca055c962d8bf32c66a45af0b0c6a5208f832b0aa11cb7d'
def values(name):
 with (here/name).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def xml(x):return et.tostring(x,method='c14n',exclusive=True)
def math(doc):return [xml(x) for x in doc._element.xpath('.//m:oMath')]
def text(x):return ''.join(t.text or '' for t in x.iter(qn('w:t'),qn('m:t')))
def refs(doc):return [text(p._p) for p in doc.paragraphs if re.match(r'^\[\d+\] ',text(p._p))]
def in_body(d):
 pars=[text(p._p) for p in d.paragraphs]
 return pars[next(i for i,s in enumerate(pars) if i>50 and s.startswith('第一章') and d.paragraphs[i]._p.xpath('./w:bookmarkStart')):next(i for i,s in enumerate(pars) if s.startswith('复核记录见 fleet_chain_'))+1]
def tbl(t):return [[c.text.replace(' ','').replace('−','-') for c in r.cells] for r in t.rows]
a,b,c=[Document(p)for p in (src,master,blind)]
assert len(math(a))==170 and len(math(b))==172 and Counter(math(a))<=Counter(math(b)) and math(b)==math(c)
assert len(refs(a))==38 and refs(a)==refs(b)==refs(c)
assert in_body(b)==in_body(c) and len(in_body(c))>800
assert len(b.tables)==len(c.tables)==93
for u,v in zip(b.tables,c.tables):
 assert text(u._tbl)==text(v._tbl) and len(u.rows)==len(v.rows)
 if xml(u._tbl)!=xml(v._tbl):assert u._tbl.xpath('.//w:instrText')
original={xml(r._tbl) for r in b.tables}
assert sum(1 for t in a.tables if xml(t._tbl) in original)==83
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
 lines=part.splitlines();h=lines[0].split();assert h[2]==h[8] and h[4]=='93'
 actual={k:(pg,cache)for k,pg,cache in (l.split() for l in lines[1:] if not l.startswith('NAV '))}
 assert len(actual)==n
 for f in d._element.xpath('.//w:fldSimple'):
  key=f.get(qn('w:instr')).split()[1];assert actual[key]==(text(f),text(f))
 names=d._element.xpath('.//w:bookmarkStart/@w:name')
 assert len(set(names))==len(names)
 assert len([x for x in lines if x.startswith('NAV ')])==12 and set(actual)<=set(names)
 print('Word',h[2],'pages;',n,'matching PAGEREFs;',h[9])
print('All 170 pre-existing math objects retained + 2 new. All 83 untouched tables intact, table 5-9 extended, 9 tables added. Both texts, 38 references, 93 tables and 172 OMML identical. 67 master field instructions unchanged; blind identity check passed.')
T={text(z._tbl.getprevious()).split('　')[0]:tbl(z)for z in b.tables}
arms=['B1','B2','B2G','B3','B3G']
L={(int(r['scenes']),r['rule']):r for r in values('paired_levels.csv')}
assert len(L)==10
ci=values('paired_intervals.csv')
assert len(ci)==72 and all(r['valid_draws']==r['draws']=='10000' for r in ci)
for nr,arm in enumerate(arms,1):
 for n,tag in [(32,'f'),(94,'g')]:
  r=L[n,arm];row=T['表6-25'+tag][nr]
  if n==32:
   assert T['表6-25e'][nr][1:3]==[r['depart_late'],r['depart_5']]
   assert T['表6-25e'][nr][-2:]==[r['overtime'],r['late_return']]
   assert row[1:4]==[r[k]for k in ('paxok','cargo','both')]
   if nr>1:assert row[4]==format(float(r['dkm']),'.3f')
  else:
   assert row[1:5]==[r[k]for k in ('depart_late','paxok','cargo','both')]
  if nr>1:assert row[-3:]==[format(float(r[k]),'.3f')for k in ('pay','dual','pay10')]
 if nr>1:
  r=L[32,arm]
  assert T['表6-26a'][3+nr][-4:]==[format(float(r[k]),'.2f')for k in r if k.startswith('break_even_')]
for z,row in zip(values('核算结果/表4-7a_汇总.csv'),T['表4-7a'][1:],strict=True):
 assert row[1:]==[str(int(z['old'])+int(z['new'])),z['ok'],z['early5'],z['ride5'],z['ride10']]
for z,row in zip(values('核算结果/表4-2a_汇总.csv'),T['表4-2a'][1:],strict=True):
 assert row[1:]==[z['independent_zero'],z['n8_zero'],z['n9_zero'],z['n8']+'／'+z['ok8'],z['n9']+'／'+z['ok9'],z['early5_9']]
assert T['表5-9'][-1][-1].startswith('0.138') and '0.075' in T['表5-9'][-1][-1]
print('Chapter 4/5/6 table checks and 72 paired intervals passed.')
for n,name,path in [(32,'audit.csv.gz','raw'),(94,'audit94.csv.gz','raw94')]:
 with gzip.open(here/name,'rt')as f:rows=list(csv.DictReader(f))
 assert len(rows)==n*30*5 and len(list((here/path).glob('*.json.gz')))==n*30
 q=Counter(int(z['scene'])for z in rows if int(z['connections'])>0)
 pairs=0
 for f in (here/path).glob('*.json.gz'):
  if int(f.stem.split('_')[0]) in q:continue
  with gzip.open(f)as stream:rec=json.load(stream)
  for j in [1,2]:
   orig,guard=rec[j],rec[j+2]
   assert not orig.pop('guard') and guard.pop('guard') and orig==guard
   pairs+=1
 print('scenes',n,'with connections',len(q),'replays',len(rows),'no-connection guard pairs identical (full logs)',pairs)
for p in [src,master,blind]:print(sha(p),p.name)
