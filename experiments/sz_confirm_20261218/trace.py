"""Read-only trace of original decoding, without interfering with chosen actions."""
from pilot import *
import collections,csv
M=models()
s=torch.load(D/'sample.pt',map_location='cpu',weights_only=True)['data']
stats=[]
for a,m in M.items():
 orig=m._get_log_p
 def observe(fixed,state,*args,**kw):
  out=orig(fixed,state,*args,**kw)
  logits=out[0][0,0]
  cd=kw['consecutive_depot'].item()
  trace.append((int(logits.argmax()),int(state.prev_a.item()),int(torch.isfinite(logits[1:1+2*n]).sum()),bool(torch.isfinite(logits[-1])),int(cd),int(state.used_vehicles.item())))
  return out
 m._get_log_p=observe
 for i,sample in enumerate(s,288):
  trace=[];sub,n,keep=prep(sample)
  raw,f,seq=nn(sub,n,m)
  x=c.read(D/'plans'/f'{i}.json')[a]
  assert seq==x['seq']==[t[0] for t in trace]
  missing=n-f-x['initial']['completed']-seq.count(2*n+1)
  assert missing>=0
  noop=[r for r in trace if r[0]==r[1]==0]
  stats.append(dict(scene=i,key=a,passengers=n,initial=x['initial']['completed'],rejected_actions=seq.count(2*n+1),short_cancel=f,
      remainder=missing,noops=len(noop),service_possible=sum(t[2]>0 for t in noop),depot_limit=int(trace[-1][4]>=m.max_consecutive_depot),vehicles=trace[-1][5]))
 m._get_log_p=orig
for a in M:
 z=[r for r in stats if r['key']==a and r['remainder']]
 print(a,len(z),sum(r['remainder'] for r in z),sum(r['depot_limit'] for r in z),sum(r['service_possible']>0 for r in z),flush=True)
with (D/'trace.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=stats[0]);w.writeheader();w.writerows(stats)
