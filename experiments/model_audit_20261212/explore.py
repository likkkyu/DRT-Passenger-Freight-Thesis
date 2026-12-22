import sys,json,gzip
from pathlib import Path
exp=Path(__file__).resolve().parent.parent
def read(p):return json.load(gzip.open(p) if str(p).endswith('.gz') else open(p))
def show(d,n=2):
 if n==0:return str(d)[:20]
 if isinstance(d,list):return [len(d),show(d[0],n-1) if len(d) else '']
 if isinstance(d,dict):return {k:show(v,n-1) for k,v in list(d.items())[:30]}
 return d
if __name__=='__main__':
 for p in sys.argv[1:]:print(p,show(read(p),3))
