from core import *
import time
def run(seed,arm,steps):
 folder=D/(arm+'_'+str(seed))
 folder.mkdir()
 p=read(D/'data/profile.json') if arm=='new' else old
 alpha={'low':500,'high':620}.get(arm,575)
 cfg=setup(p,alpha)
 m=model_for(seed)
 opt=torch.optim.Adam(m.parameters(),lr=1e-5,weight_decay=1e-5)
 torch.manual_seed(261221600+seed)
 rows=dataset('train')
 dump(folder/'params.json',dict(config=cfg,profile=p,seed=seed,steps=steps))
 for i in range(steps):
  start=time.monotonic()
  b=rows[i*4:i*4+4]
  j,ll,actions=forward(m,b,True)
  rec=[verify(x,a,cfg,p) for x,a in zip(b,actions)]
  assert max(abs(float(v)-r['objective']) for v,r in zip(j.detach(),rec))<.02
  adv=j.detach()-j.detach().mean()
  loss=(adv*ll).mean()
  opt.zero_grad()
  loss.backward()
  norm=float(torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True))
  opt.step()
  dump(folder/f'b{i:02d}.json',dict(loss=float(loss.detach()),norm=norm,j=j.detach().tolist(),rows=rec,seconds=time.monotonic()-start))
  if (i+1)%16==0 or i==steps-1:
   torch.save(m.state_dict(),folder/f'step{i+1}.pt')
  if i%8==0:print(seed,i,norm,time.monotonic()-start,flush=True)
if __name__=='__main__':run(int(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
