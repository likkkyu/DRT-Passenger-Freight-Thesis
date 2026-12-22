from core import *
import time,random
sys.path.insert(0,str(E/'audit_v2_20261126'))
from cached_insertion import make_start
from search import solve
cfg=setup(read(D/'data/profile.json'),575)
prof=read(D/'data/profile.json')
seeds=[1234,4321,8765]
families=['zero','base']
labels=[f'{k}_{s}' for k in families for s in seeds]+['nearest','insertion']
def get_model(name):
 if name=='insertion':return None
 k,s=name.split('_') if '_' in name else (name,1234)
 m=model_for(int(s),k=='random')
 if k in ['base','low','high','new']:
  m.load_state_dict(torch.load(D/name/'step64.pt',map_location='cpu',weights_only=True))
 return m
def construct(m,label,x):
 if label=='insertion':
  eng=RouteEngine(x,cfg,prof)
  return eng.actions(make_start(eng))
 if label=='nearest':
  xy=torch.cat((x['depot'][None,:],x['loc']))
  dist=torch.cdist(xy,xy,compute_mode='donot_use_mm_for_euclid_dist')
  def nearest(scores,mask):
   current=int(m._lazy_certificate_state.prev_a.item())
   rank=torch.cat((-dist[current],torch.tensor([-20.])))
   rank[0]=-10.
   return type(m)._select_node(m,rank[None,:].masked_fill(mask,-torch.inf),mask)
  m._select_node=nearest
 return forward(m,[x])[2][0]
def trial(m,label,x,mode):
 clock=time.monotonic
 t=clock()
 actions=construct(m,label,x)
 raw=clock()-t
 out=dict(raw=verify(x,actions,cfg,prof),seconds=raw)
 if mode=='raw':return out
 budget=3. if mode=='time' else 90.
 if raw>=budget:
  out.update(final=None,iterations=0,elapsed=raw)
  return out
 start=clock()
 engine=RouteEngine(x,cfg,prof)
 initial=split_actions(actions,50)
 left=budget-raw-(clock()-start)-.02
 res=solve(engine,initial,1234,left,1000 if mode=='time' else 5) if left>0 else None
 elapsed=raw+clock()-start
 chosen=res['actions'] if res and elapsed<=budget else actions
 if mode=='work':assert res and res['iterations']==5 and elapsed<=budget
 out.update(final=verify(x,chosen,cfg,prof),iterations=res['iterations'] if res else 0,elapsed=elapsed,fallback=chosen is actions)
 return out
def run(split,mode,names,count):
 if split=='test':
  for path,h in read(D/'lock.json').items():assert sha(E.parent/path)==h,path
 models={l:get_model(l) for l in names}
 warm=dataset('warm')[0]
 for l,m in models.items():verify(warm,construct(m,l,warm),cfg,prof)
 rows=dataset(split)
 folder=D/(split+'_'+mode)
 folder.mkdir(exist_ok=True)
 for i,x in enumerate(rows[:count]):
  todo=names.copy()
  random.Random(261221730+i).shuffle(todo)
  for l in todo:
   path=folder/f'{i:02d}_{l}.json'
   if path.exists():continue
   out=trial(models[l],l,x,mode)
   dump(path,out)
   if i%8==0:print(split,i,l,out['raw']['completed'],round(out['seconds'],3),flush=True)
if __name__=='__main__':
 split,mode,count,*names=sys.argv[1:]
 run(split,mode,names or labels,int(count))
