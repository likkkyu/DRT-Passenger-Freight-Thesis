from core import *
from state_mcvrptw_v2 import StateMCVRPPDTW as State
from completion_guard import completion_order
r=read(E/'sensitivity_20261030/guard_regression/failure317.json')
x={k:torch.tensor(v).unsqueeze(0) for k,v in r['sample'].items() if isinstance(v,list)}
s=State.initialize(x,**kw)
stopped=None
for step,a in enumerate(r['actions']):
 mask=s.get_mask()
 if s.has_open_started_orders().any():
  assert mask[0,0,0] and mask[0,0,s.reject_index]
 if mask[0,0,a] or not s._hard4_certify_one(0,a,mask):
  stopped=step;break
 if a in (0,s.reject_index):
  mask=s._hard4_materialize_full(mask,[0])
 s=s.update(torch.tensor([a]),current_mask=mask)
assert stopped is not None and stopped<37,stopped
left,right=[read(D/(k+'.json'))['rows'] for k in ('lazy','complete')]
assert len(left)==len(right)==6
assert [(v['case'],v['actions']) for v in left]==[(v['case'],v['actions']) for v in right]
from guard import operate
p=read(D/'data/profile.json')
c=setup(p,575)
for i,x in enumerate(dataset('dev')[:2]):
 for limit in (None,5):
  y=operate(x,[],c,p,limit)
  print(i,limit,{k:v for k,v in y.items() if isinstance(v,(int,float))})
print('passed',stopped)
