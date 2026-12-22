"""Post-run check independent of solver clocks. Repeat pre-dispatch neural decisions."""
from pilot import *
import numpy as np, gzip
from collections import Counter
from hashlib import sha256
def sha(p):return sha256(p.read_bytes()).hexdigest()
def check():
 for manifest in ['locked.sha256','replay.sha256']:
  for line in (D/manifest).read_text().splitlines():
   h,f=line.split(maxsplit=1);assert sha(D/f)==h
 src=E/'shenzhen_real_road_20261112'
 train=src/'road_native_training_pool_v3_merged_n512.pt'
 assert sha(train)==lock['development_pool_sha256']
 def load(f):return torch.load(f,weights_only=True,map_location='cpu')['data']
 old=load(train)
 formal=load(D/'sample.pt')
 def signature(z):return tuple(sorted(z['road_node_ids'].tolist()))
 assert len(formal)==64 and len(set(map(signature,formal)))==64
 assert not set(map(signature,formal))&set(map(signature,old+c.pool+load(E/'sz_drl_bridge_20261217/sample.pt')+load(E/'wtc_fair_20261214/new.pt')))
 for z in old+formal:
  m=z['pd_pair_mask'];assert torch.equal(m,m.T) and int(m.sum())==100
 for spec in lock['models']:
  fn=E.parent/spec['training_protocol']
  assert sha(fn)==spec['training_protocol_sha256']
  assert STATE_KWARGS==c.read(fn)['state_kwargs']
 assert c.read(src/'formal_p1_v1/plan.json')['normalization_profile']==c.p['profile']
 print('training pool and protocols OK',len(old),flush=True)
 M=models()
 for i,s in enumerate(formal,288):
  sub,n,keep=prep(s);p=c.read(D/'plans'/f'{i}.json')
  assert set(p)==set(M)|{'I'}
  for a,x in p.items():
   assert x['passengers']==n
   if a!='I':
    r,f,q=nn(sub,n,M[a])
    assert f==x['forced'] and q==x['seq']
   else:r=make_start(c.RoadRouteEngine(sub,c.p['config'],c.p['profile'],vehicles=9))
   assert [[keep[(u-1)%n]+1+50*(u>n) for u in t] for t in r]==x['raw']
   for field in ['raw','ref']:
    au=audit_routes(s,x[field],c.p['config'],vehicles=9)
    assert au['valid'] and au['completed']==x['initial' if field=='raw' else 'after']['completed']
  if i%16==15:print('rechecked',i,flush=True)
 print('replayed all 256 constructors and audited 512 route plans')
if __name__=='__main__':check()
