"""Post hoc matched bridge tests. Only the same scenes across both versions."""
import pandas as pd, numpy as np,json,gzip
from pathlib import Path
D=Path(__file__).resolve().parent
N=D/'no_idle'
out=[];means=[];reuses=[]
A=['1234','4321','8765']
def boot(scope,contrast,m,x):
 ix=np.random.default_rng(26121703).integers(0,len(x),(20000,len(x)))
 l,h=np.quantile(np.array(x)[ix].mean(1),[.025,.975])
 out.append(dict(scope=scope,comparison=contrast,metric=m,n=len(x),mean=np.mean(x),low=l,high=h))
def load(p,n):return pd.read_csv(p/(n+'.csv'),dtype={'key':str})
for i in range(224,288):
 old,new=[json.loads((p/f'plans/{i}.json').read_text()) for p in (D,N)]
 logs=[json.load(gzip.open(p/f'results/{i}.gz')) for p in (D,N)]
 for k in ['I']+A:
  a=old[k];b=new[k]
  same=a['raw']==b['raw'];both=not (a['bad'] or b['bad'])
  reuse=a['buffer']==b['buffer'] and both
  if k=='I':assert a==b
  else:assert same==b.get('reused_search',False)
  if same:assert a['ref']==b['ref'] and a['buffer']==b['buffer']
  if reuse:assert [r for r in logs[0] if r['key']==k]==[r for r in logs[1] if r['key']==k]
  reuses.append(dict(scene=i,key=k,raw_identical=same,both_pass=both,buffer_identical=a['buffer']==b['buffer'],reuse=reuse))
u=pd.DataFrame(reuses);u.to_csv(D/'reuse.csv',index=False)
print(u.groupby('key').sum())
def agg(q):
 return {k:q[q.key==k].set_index('scene').sort_index() for k in ['I']+A}
def wide(data,m):
 return np.stack([data[a][m].to_numpy() for a in A]).mean(0)
def compare(u,v,scope,metrics):
 for m in metrics:
  old=wide(u,m);fixed=wide(v,m);ins=v['I'][m].to_numpy()
  assert np.allclose(ins,u['I'][m])
  means.append(dict(scope=scope,n=len(old),metric=m,original=old.mean(),no_idle=fixed.mean(),insertion=ins.mean()))
  boot(scope,'no_idle-original',m,fixed-old)
  boot(scope,'no_idle-insertion',m,fixed-ins)
for p in [D,N]:
 t=load(p,'trace')
 print(p.name,t.groupby('key')[['initial','rejected_actions','short_cancel','remainder','noops','depot_limit']].sum())
 assert len(t)==192 and (t.initial+t.rejected_actions+t.short_cancel+t.remainder==t.passengers).all()
 if p==N:assert t.remainder.sum()==t.noops.sum()==0
a,b=[agg(load(p,'planning')) for p in (D,N)]
compare(a,b,'initial',['initial_pct','post_pct','initial','after','confirmed','initial_s','trip','unchanged'])
o,n=[load(p,'scene_means') for p in (D,N)]
common=sorted(set(o.scene)&set(n.scene))
print('paired sample',len(common))
for h in ['B','T10','J2']:
 a,b=[agg(x[(x.policy==h)&x.scene.isin(common)]) for x in (o,n)]
 compare(a,b,h,['both','all_pct','book_pct','loss','net','money','money10','p95_delay','ride10','overtime','shared','trip','pax','accepted','km','extra_km','cargo'])
a,b=[agg(load(p,'all_scenes').query('policy=="J2"')) for p in (D,N)]
compare(a,b,'all64',['served_pct','both','confirmed','success'])
for frame,filename in [(means,'means'),(out,'intervals')]:
 df=pd.DataFrame(frame)
 df.to_csv(D/('bridge_'+filename+'.csv'),index=False,float_format='%.9g')
 print(df[(df.scope!='B')&(df.scope!='T10')&df.metric.isin(['initial_pct','post_pct','both','all_pct','loss','money','shared','served_pct','success'])].round(4).to_string(index=False))
