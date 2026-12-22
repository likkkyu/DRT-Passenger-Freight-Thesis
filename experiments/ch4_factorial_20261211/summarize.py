from pathlib import Path
import json, numpy as np,csv
here=Path(__file__).parent
rows=json.loads((here/'runs.json').read_text())
assert len(rows)==128
arms=[rows[i::4] for i in range(4)]
metrics=[]
for i,arm in enumerate(arms):
 assert all(arm[j]['ref']==arms[0][j]['ref'] and arm[j]['cargo']==arms[0][j]['cargo'] and arm[j]['pax']==arms[0][j]['pax'] for j in range(32))
 vals=[]
 for r in arm:
  a,x=r['old'];b,y=r['new'];d=np.asarray(r['delta']);vals.append([a,b,a+b,x,y,x+y,x+y-r['refkm'],r['newtrips'],*d.mean(0),*np.percentile(d,90,axis=0),r['seconds']])
 metrics.append(np.array(vals))
m=np.array(metrics);boot=np.random.default_rng(261211).integers(32,size=(20000,32))
effects={}
for name,x in [('重排，无新增',m[1]-m[0]),('重排，可新增',m[3]-m[2]),('新增，保序',m[2]-m[0]),('新增，可重排',m[3]-m[1]),('交互',m[3]-m[2]-m[1]+m[0])]:
 y=x[:,2];effects[name]=[y.mean(),*np.percentile(y[boot].mean(1),[2.5,97.5])]
out=dict(means=m.mean(1).tolist(),totals=m.sum(1)[:,:3].astype(int).tolist(),effects=effects,refkm=np.mean([r['refkm'] for r in arms[0]]),elapsed=[m[:,:,-1].min(),m[:,:,-1].max()],maxdelay=[max(d[0] for r in a for d in r['delta']) for a in arms],changed=[sum(any(tuple(n for n in t if (n-1)%50 in r['pax'])!=tuple(ref) for t,ref in zip(r['routes'],r['ref'])) for r in a) for a in arms])
(here/'summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(out)
