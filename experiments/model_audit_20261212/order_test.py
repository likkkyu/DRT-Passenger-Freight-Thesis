from controlled import *
import controlled
class Wide(Trial):
 def _enumerate_candidates(self,now,order):
  # Preserve all feasible D1 choices before spending residual budget on relocating an existing pair
  self.policy='insertion'
  try:base=super()._enumerate_candidates(now,order)
  finally:self.policy='resequence'
  old=ds.insertion_options
  def additional(engine,state,plan,v,minimum_orders=4,**kw):
   if v==order and minimum_orders==4:return []
   return old(engine,state,plan,v,minimum_orders,**kw)
  ds.insertion_options=additional
  try:bonus=super()._enumerate_candidates(now,order)
  finally:ds.insertion_options=old
  return sorted(base+bonus,key=lambda x:x[:4])
def wider(job):
 controlled.Trial=Wide
 return controlled.run(job)
if __name__=='__main__':
 with Pool(2) as pool:
  for b in (500,1500):
   D=pd.DataFrame(pool.map(wider,[(i,'resequence',g,b) for i in range(32) for g in [0,1]],chunksize=2))
   print(D.groupby('guard').sum(numeric_only=True).to_string(),flush=True);D.to_csv(f'wide{b}.csv',index=False)
