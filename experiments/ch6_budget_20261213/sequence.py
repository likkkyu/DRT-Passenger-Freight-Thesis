"""B3 mechanism diagnostic. Only candidate enumeration order changes."""
from experiment import *
import simulate as source
import wide_accel,accel
class Across(source.Online):
 def _enumerate_candidates(self,now,order):
  assert self.policy=='resequence'
  self.phase=2
  keep=super()._enumerate_candidates(now,order)
  self.phase=4
  extra=super()._enumerate_candidates(now,order)
  return sorted(keep+extra,key=lambda v:v[:4])
def compare(pair):
 i,j=pair;file=V/'order'/f'{i:03}_{j:02}.json.gz'
 if file.exists():
  with gzip.open(file,'rt') as f:assert len(json.load(f))==6
  return i,j,'cached'
 source.Online=Across
 accel.accelerate=wide_accel.accelerate
 data=[]
 for reserve,b in ((0,500),(0,1500),(0,6000),(0,250000),(10,1500),(20,1500)):
  x=simulate(i,j,'B3',reserve=reserve,limit=b,fast=True)
  d=record(x)
  if b==250000:assert not d['caps']
  data.append([d,x['counts'],x['choices']])
 tmp=file.with_suffix('.tmp')
 with gzip.open(tmp,'wt',compresslevel=4) as f:json.dump(data,f,default=lambda x:x.item(),separators=(',',':'),allow_nan=False)
 tmp.replace(file)
 return i,j
if __name__=='__main__':
 jobs=[(s['scene'],j) for s in scenes for j in range(30)]
 t=time.monotonic()
 with Pool(3) as pool:
  for n,o in enumerate(pool.imap_unordered(compare,jobs)):
   if n%30==0 or n==959:print(n+1,round(time.monotonic()-t,1),o,flush=True)
