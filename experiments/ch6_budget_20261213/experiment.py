from pathlib import Path
import sys,os,gzip,json,time,hashlib,random
from multiprocessing import Pool
V=Path(__file__).resolve().parent
E=V.parent/'dynamic_calibrated_20261212'
sys.path.insert(0,str(E))
from simulate import simulate,scenes
from checklog import verify
import numpy as np
ARMS=[('A2',0),('A3',0),('B2',0),('B3',0),('B2',10),('B3',10),('B2',20),('B3',20)]
def record(x):
 x=json.loads(json.dumps(x));d,_=verify(x)
 d.update(limit=x['limit'],peak=max(x['counts']),rounds=len(x['counts']),run_hash=hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest())
 return d
def job(pair):
 i,j=pair
 file=V/'raw'/f'{i:03}_{j:02}.json.gz'
 if file.exists():
  with gzip.open(file,'rt') as f:assert len(json.load(f))==32
  return (i,j,'cached')
 t=time.monotonic()
 orig={}
 for res in (0,10):
  with gzip.open(E/'raw'/f'{i:03}_{j:02}_20_{res}.json.gz','rt') as f:
   for x in json.load(f):orig[x['arm'],res]=x
 data=[];peak=0
 for a,res in ARMS:
  for b in (1500,500,6000,250000):
   while True:
    x=simulate(i,j,a,reserve=res,limit=b,fast=True)
    if b<250000 or max(x['counts'])<b:break
    b*=4
   if b==1500 and res!=20:
    y=orig[a,res]
    assert json.loads(json.dumps(x))==y,(i,j,a,res,[k for k in x if json.loads(json.dumps(x[k]))!=y[k]])
   peak=max(peak,max(x['counts']))
   d=record(x)
   # All the choices and per-epoch screening counts suffice for an exact simulation replay.
   data.append([d,x['counts'],x['choices']])
 tmp=file.with_suffix('.tmp')
 with gzip.open(tmp,'wt',compresslevel=4) as f:json.dump(data,f,default=lambda x:x.item(),separators=(',',':'),allow_nan=False)
 tmp.replace(file)
 return i,j,peak,round(time.monotonic()-t,2)
if __name__=='__main__':
 jobs=[(s['scene'],j) for s in scenes for j in range(30)]
 assert len(jobs)==len(set(jobs))==960
 t=time.monotonic()
 with Pool(5) as pool:
  for n,o in enumerate(pool.imap_unordered(job,jobs)):
   if n%10==0 or n==959:print(n+1,round(time.monotonic()-t,1),o,flush=True)
