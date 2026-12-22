"""Exact enumeration of all permitted placements, followed by disjoint set packing."""
from pathlib import Path
import gzip,json,time
g=Path(__file__).resolve().parent
def inputs():
 with gzip.open(g/'schedule.json.gz','rt') as f:
  return json.load(f,object_hook=lambda a:{int(k) if k.isdigit() else k:v for k,v in a.items()})
def search(z,k,lost,delta):
 r=z['ref'][k];d=z['d'];m=z['m'];p=z['p'];tar=z['tar'];hi=z['hi'];lo=z['lo'];lim=z['bound']
 dep=z['dep'][k];end=min(360,dep+180)+.006
 best={};calls=0;eligible=0
 def go(u,t,j,on,load,todo,mask,km,seq):
  nonlocal calls,eligible
  calls+=1
  if j==len(r) and not on:
   if t+m[u][0]<=end:
    item=(km+d[u][0],seq)
    if mask not in best or item<best[mask]:best[mask]=item
    eligible+=1
  branch=r[j:j+1]
  if j:
   branch+=list(todo)+[v+50 for v in on if v in lost]
  for v in branch:
   start=max(t+m[u][v],tar[v] if v<=50 else lo[v])
   if start+3>end:continue
   if v<=50:
    if start>min(hi[v],tar[v]+delta)+.006 or len(on)>=6 or load+p[v]>15:continue
    live={**on,v:start+3}
   else:
    if start-on[v-50]>lim[v-50]+.006:continue
    live=on.copy();del live[v-50]
   extra=v in todo
   go(v,start+3,j+int(j<len(r) and r[j]==v),live,load+p[v],todo-{v} if extra else todo,mask|(1<<v) if extra else mask,km+d[u][v],seq+(v,))
 go(0,dep,0,{},0,lost,0,0.,())
 assert 0 in best
 return best,calls,eligible
def remove(z,h,delta):
 r=z['ref'];lost={v for v in r[h] if v<=50}
 dp={0:(0.,())};nodes=paths=0
 for k in range(len(r)):
  if k==h:continue
  choices,count,eligible=search(z,k,lost,delta)
  nodes+=count;paths+=eligible;nxt={}
  for mask,(km,seq) in dp.items():
   for b,(t,path) in choices.items():
    if mask&b:continue
    cand=(km+t,seq+(path,))
    if mask|b not in nxt or cand<nxt[mask|b]:nxt[mask|b]=cand
  dp=nxt
 mask=min(dp,key=lambda b:(-b.bit_count(),dp[b]))
 km,routes=dp[mask];unserved=sorted(v for v in lost if not mask>>v&1)
 return dict(scene=z['i'],delta=delta,remove=h,affected=len(lost),moved=mask.bit_count(),miss=len(unserved),unserved=unserved,km=km,routes=routes,nodes=nodes,paths=paths,sets=len(dp))
def rank(a):return (a['miss'],a['km'],a['remove'])
if __name__=='__main__':
 t=time.monotonic();results=[]
 for z in inputs():
  for delta in [5,15]:
   allplans=[remove(z,h,delta) for h in range(len(z['ref']))]
   best=min(allplans,key=rank);least=min(allplans,key=lambda a:(a['affected'],rank(a)))
   for row in allplans:row.update(main=row is best,small=row is least)
   results.extend(allplans)
   print(z['i'],delta,best['miss'],best['moved'],least['miss'],sum(a['nodes'] for a in allplans),round(time.monotonic()-t,2),flush=True)
 (g/'alternatives.json').write_text(json.dumps(results,separators=(',',':')))
 for delta in (5,15):
  for tag in ('main','small'):
   q=[a for a in results if a['delta']==delta and a[tag]]
   print(delta,tag,len(q),sum(a['affected'] for a in q),sum(a['moved'] for a in q),sum(a['miss'] for a in q),sum(a['miss']==0 for a in q))
