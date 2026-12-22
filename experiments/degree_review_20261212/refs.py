import json,subprocess,re,csv,difflib
from pathlib import Path
from docx import Document
b=Path(__file__).resolve().parent
d=Document(next(Path('deliverables/学位论文_20261209').glob('李*六组*docx')))
meta={x['id']:x for x in json.load(open(b/'zotero.json'))}
s={}
for a in d.element.xpath('.//w:instrText/text()'):
 if 'CSL_CITATION' not in a:continue
 j=json.loads(a[a.index('{'):]);numbers=re.findall(r'\d+',j['properties']['plainCitation']); assert len(numbers)==len(j['citationItems'])
 for n,v in zip(numbers,j['citationItems']):
  item=meta[v['id']];assert item['title']==v['itemData']['title'] and item['key']==v['uris'][0].split('/')[-1]
  s[int(n)]=item
assert len(s)==31
directory=b/'metadata';directory.mkdir(exist_ok=True)
def clean(x):return re.sub(r'[\W_]','',x.lower())
with open(b/'bibliography.csv','w',encoding='utf-8-sig') as file:
 w=csv.writer(file);w.writerow(['编号','Zotero 键','DOI','Word 书目','Crossref题名','卷','期','页码或文号','印刷年','在线年','首位作者','题名核对'])
 for n in sorted(s):
  item=s[n];doi=item['doi'];line=d.paragraphs[644+n].text;assert not doi or doi.lower() in line.lower(),(n,doi)
  fn=directory/f'{n}.json';m={}
  if doi:
   if fn.exists():m=json.load(open(fn))
   else:
    x=subprocess.run(['curl','--max-time','12','-sSL','https://api.crossref.org/works/'+doi],capture_output=True)
    try:
     o=json.loads(x.stdout)['message'];m={k:o.get(k) for k in ['title','volume','issue','page','article-number','published-print','published-online','DOI']};m['first']=o.get('author',[{}])[0].get('family');fn.write_text(json.dumps(m,ensure_ascii=False))
    except Exception:pass
  title=(m.get('title') or [''])[0];status=('一致' if clean(title)==clean(item['title']) else '复查') if title else '无返回' if doi else '无DOI'
  def year(k):return (m.get('published-'+k) or {'date-parts':[['']]})['date-parts'][0][0]
  w.writerow([n,item['key'],doi,line,title,m.get('volume'),m.get('issue'),m.get('page') or m.get('article-number'),year('print'),year('online'),m.get('first'),status])
  print(n,status,doi,flush=True)
