"""Independent Shenzhen OD sample; no search over demand seeds."""
import sys
from pathlib import Path
from multiprocessing import Pool
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'wtc_fair_20261214'))
import importlib.util
spec=importlib.util.spec_from_file_location("locked_generator",D.parent/"wtc_fair_20261214"/"generate.py")
original=importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
original.seed=2026121823
def init():
 original.init()
def task(x):
 return original.job(x)
if __name__=='__main__':
 fn=D/'sample.pt'
 assert not fn.exists()
 g=original.g
 a=g.make(n=50,samples=96,seed=original.seed,ratio=None,tw=1.,excess=1.)['data']
 b=[]
 with Pool(3,initializer=init) as p:
  for q in p.imap(task,enumerate(map(g.to_python,a))):
   b.append(q)
   if len(b)%8==0:print('generated',len(b),flush=True)
 assert len(b)==96 and len({tuple(z['road_node_ids'].tolist()) for z in b})==96
 g.torch.save(dict(seed=original.seed,data=b,graph=g.digest(g.GRAPH)),fn)
