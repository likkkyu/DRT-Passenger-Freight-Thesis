from pilot import *
from depot_noop import suppress_depot_noop
a=torch.log_softmax(torch.tensor([[[1.,3.,-torch.inf]],[[2.,-torch.inf,-torch.inf]],[[1.,2.,3.]]]),-1)
b=suppress_depot_noop(a,torch.tensor([True,True,False]))
assert torch.isneginf(b[0,0,0]) and b[0,0,1]==0 and torch.isneginf(b[0,0,2])
assert torch.allclose(b[1:],a[1:]) and torch.allclose(b.exp().sum(-1),torch.ones(3,1))
print('synthetic masks passed')
M=models()
for i in [6,12,13]:
 sub,n,keep=prep(c.pool[i])
 for k,m in M.items():
  r,f,z=nn(sub,n,m)
  a=audit_routes(sub,r,c.p['config'],vehicles=9)
  print(i,k,n,a['completed'],f,z.count(2*n+1))
  assert a['valid'] and n==a['completed']+f+z.count(2*n+1)
  assert not any(p==v==0 for p,v in zip([0]+z,z))
