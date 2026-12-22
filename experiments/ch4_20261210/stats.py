import json,numpy as np
from pathlib import Path
rows=json.loads(Path(__file__).with_name('results.json').read_text())
assert len(rows)==384
g=[rows[j::12] for j in range(12)]
for j,a in enumerate(g):
 print(j,*(round(np.mean([r[k] for r in a]),4) for k in ('offered','cargo','km','energy')),np.mean([r['delay'] for r in a],0).round(3),np.mean([r['p90'] for r in a],0).round(3),np.sum([r['counts'] for r in a],0))
print(sum(r['pax'] for r in g[0]),sum(r['trips'] for r in g[0]))
for i,j in [(3,0),(7,4),(2,8),(2,10)]:
 delta=np.array([r['cargo']-s['cargo'] for r,s in zip(g[i],g[j])])
 print(i,j,delta.mean(),np.percentile(np.random.default_rng(261210).choice(delta,(20000,32)).mean(1),[2.5,97.5]),sum(delta>0),sum(delta==0),sum(delta<0))
joint=json.loads(Path(__file__).with_name('joint.json').read_text())
assert len(joint)==256
for k in range(8):
 vals=[]
 for j in range(32):
  a=joint[8*j:8*j+8]
  b,h=a[k]['b'],a[k]['h']
  feasible=[r for r in a if r['maxima'][0]<=b+.006 and r['maxima'][1]<=h+.006]
  best=max(feasible,key=lambda r:r['cargo'])
  pax=set(sum(g[0][j]['passenger_routes'],[]))
  mixed=sum(sum(v<=50 and v not in pax for v in t) for t in best['routes'] if set(t)&pax)
  vals.append([a[k]['cargo'],best['cargo'],mixed,best['trips']])
 print(k,np.mean(vals,0))
