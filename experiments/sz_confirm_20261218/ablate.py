from pilot import *
from nets.attention_model import AttentionModel as Net
import csv
from multiprocessing import Pool
def init():
 global W,R,S
 W=models(); R={}
 for r in lock['models']:
  a=str(r['initial_model_seed'])
  ck=torch.load(E.parent/r['checkpoint'],map_location='cpu',weights_only=False)
  torch.manual_seed(int(a))
  m=build_model(ck);m.eval();m.set_decode_type("greedy")
  assert any(not torch.equal(q,p) for q,p in zip(m.parameters(), W[a].parameters()))
  R[a]=m
 S=torch.load(D/'sample.pt',weights_only=True,map_location='cpu')['data']
def one(i):
 sub,n,_=prep(S[i-288]); out=[]
 fixed=Net._get_log_p
 try:
  for group,weights in [('random',R),('original',W)]:
   Net._get_log_p=fixed if group=='random' else Net._before_noop_fix
   for a,m in weights.items():
    routes,f,q=nn(sub,n,m)
    au=audit_routes(sub,routes,c.p['config'],vehicles=9)
    assert au['valid'] and all(len(r)>=8 for r in routes) and len(routes)<=9
    left=n-au['completed']-q.count(2*n+1)-f
    assert left>=0 and (group=='original' or left==0)
    out.append(dict(scene=i,key=a,group=group,n=n,completed=au['completed'],forced=f,reject=q.count(2*n+1),left=left,actions=json.dumps(q)))
 finally:Net._get_log_p=fixed
 return out
if __name__=='__main__':
 with Pool(2,initializer=init) as workers, open('ablate.csv','x') as f:
  for j,rows in enumerate(workers.imap(one,range(288,352))):
   if not j:
    writer=csv.DictWriter(f,fieldnames=rows[0]); writer.writeheader()
   writer.writerows(rows)
   if j%8==7:print(j+1,flush=True)
