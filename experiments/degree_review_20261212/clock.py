from pathlib import Path
import sys,json,os
base=Path(__file__).resolve().parent
src=base.parent/'dynamic_calibrated_20261212'
sys.path.insert(0,str(src))
import simulate as sim
import verify as audit
import pandas as pd
from multiprocessing import Pool
def run(job):
 i,r,seed=job
 sim.RELEASE=audit.RELEASE=seed;sim.case.cache_clear();audit.inputs.cache_clear()
 out=base/'clocks'/f'{i}_{r}_{seed}.csv'
 if out.exists():return ('exists',i,r)
 arr=[]
 for j in range(30):
  for arm in ['B2','B3']:
   x=sim.simulate(i,j,arm,cv=.2,reserve=r,fast=True)
   row,ride=audit.verify(json.loads(json.dumps(x)))
   assert len(ride)==row['pax']
   arr.append(dict(stream=seed,**row))
 pd.DataFrame(arr).to_csv(out.with_suffix('.tmp'),index=False)
 out.with_suffix('.tmp').replace(out)
 return i,r,len(arr)
if __name__=='__main__':
 with Pool(4) as pool:
  for ix,y in enumerate(pool.imap_unordered(run,[(x['scene'],r,s) for s in range(1,5) for r in [10,20] for x in sim.scenes])): print(ix,y,flush=True)
