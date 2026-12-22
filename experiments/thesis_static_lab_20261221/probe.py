"""One shared trajectory batch, compare the gradient before and after clipping."""
from core import *
m=model_for(1234)
setup(old,575)
torch.manual_seed(261221600+1234)
j,ll,actions=forward(m,dataset('train')[:4],True)
b=read(D/'base_1234/b00.json')
assert actions==[r['actions'] for r in b['rows']]
n=torch.tensor([a.count(101) for a in actions],dtype=j.dtype)
def probe(v):
 m.zero_grad(set_to_none=True)
 ((v-v.mean())*ll).mean().backward(retain_graph=True)
 g=torch.cat([p.grad.flatten() for p in m.parameters() if p.grad is not None]).double()
 return float(g.norm()),g/g.norm()
j=j.detach()
g0,u=probe(j)
for k,v in [('original',j),('500',j-75*n),('620',j+45*n),('divide575',j/575),('rejection only',n),('operation only',j-575*n)]:
 norm,w=probe(v)
 print(k,norm,float(u@w),float((u-w).norm()))
