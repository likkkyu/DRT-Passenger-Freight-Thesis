"""Check cross-schedule service transitions using only Python's standard library."""
from collections import Counter,defaultdict
from pathlib import Path
import csv,json,gzip,math
g=Path(__file__).resolve().parent
def read(name):
 with gzip.open(g/name,'rt') as f:return list(csv.DictReader(f))
trials=read('states.csv.gz');assert len(trials)==5760
runs={}
for flex,name in enumerate(['runs.csv.gz','flexible.csv.gz']):
 for a in read(name):
  key=(str(flex),a['scene'],a['rep'],a['arm'],a['supply']);assert key not in runs;runs[key]=a
assert len(runs)==11520
assert len({(a['flex'],a['scene'],a['rep'],a['arm']) for a in trials})==5760
counts=defaultdict(Counter);cents=defaultdict(Counter);pairs=defaultdict(set)
for a in trials:
 ids=a['ids'].split(',');assert len(set(ids))==len(a['full'])==len(a['less'])==len(ids)
 key=a['flex'],a['scene'],a['rep'],a['arm']
 tag=a['flex'],a['arm'];f,l=a['full'],a['less']
 assert set(f)<=set('01') and set(l)<=set('01x')
 for status,name in ((f,'full'),(l,'less')):
  rec=runs[key+(name,)]
  assert status.count('1')==int(rec['paxok']) and status.count('x')==int(rec['unserved'])
  assert len(ids)==int(rec['base_n'])
  v=1 if name=='full' else -1
  cents[tag]['cost']+=v*(float(rec['km'])+13.4*int(rec['overtime'])-8*int(rec['cargo']))
  cents[tag]['minutes']+=v*float(rec['duration'])
 for pid,b,c in zip(ids,l,f):
  counts[tag][b+c]+=1
  if b=='1' and c=='0':pairs[tag].add((a['scene'],pid))
print("less -> full. x is unassigned, 1 passes, 0 fails.")
for tag in sorted(counts):
 c=counts[tag];assert sum(c.values())==28740
 assert c['x0']+c['x1']==(143 if tag[0]=='0' else 134)*30
 net=c['01']-c['10']+c['x1']
 p=cents[tag]['cost']/960;t=cents[tag]['minutes']/960
 print(tag,sorted(c.items()),'restored compliant',c['x1'],'common balance',c['01']-c['10'],'net',net,'mean',net/960,'exposed distinct',len(pairs[tag]),'pay,minutes,pay@10,per@10',p,t,p+t/6,(p+t/6)*960/net)
