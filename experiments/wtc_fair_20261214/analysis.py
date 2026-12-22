import json,sys,gzip,hashlib
import numpy as np,pandas as pd
from pathlib import Path
D=Path(__file__).resolve().parent
sets={'T':['T'+str(i) for i in range(10,21,2)]}
for k in 'MFJ':sets[k]=['T10']+[k+str(i) for i in range(6)]
keys=['B']+sets['T']+[k+str(q) for k in 'MFJ' for q in range(6)]
cols=['both','loss','net','money','money10','paxok','pax','overtime','trip','accepted','cargo','gain','ride10']
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def sample(mode):
 plan=D/'fixed.json' if mode=='fresh' else D.parent/'wtc_guard_20261214'/'fixed.json'
 ids=sorted(x['scene'] for x in json.loads(plan.read_text()) if not x['bad'] and x['group']==mode)
 names=keys if mode!='check' else ['B']+sets['J']
 assert sorted(int(f.stem) for f in (D/mode).glob('*.gz'))==ids
 data=[]
 for i in ids:
  a=json.load(gzip.open(D/mode/f'{i:03}.gz'))
  assert [(z['scene'],z['rep'],z['policy']) for z in a]==[(i,j,k) for j in range(30) for k in names]
  for z in a:
   if z['policy']=='B':base=z
   assert z['trip']==base['trip'] and z['pax']==base['pax'] and z['accepted']==len(z['choices'])
   assert z['loss']==len(z['lost']) and z['net']==base['paxok']-z['paxok']==z['loss']-z['gain']
   data.append([z[c] for c in cols])
 x=np.array(data,dtype=float).reshape(len(ids),30,len(names),-1);assert np.isfinite(x).all()
 print(mode,x.shape,'pax,trip',x[:,0,0,[6,8]].sum(0))
 return x,names
def mix(t,g,target):
 # t shape draws x arms x metrics
 ix=[keys.index(k) for k in sets[g]]
 Q=t[:,ix,0];q=t[:,1,0]*target
 hit=(Q[:,:-1]>=q[:,None])&(Q[:,1:]<=q[:,None])&(np.diff(Q)<0)
 first=hit.argmax(1)
 W=np.zeros(t.shape[:2])
 a=np.arange(len(t));l=Q[a,first];r=Q[a,first+1]
 w=(q-r)/np.where(l>r,l-r,1)
 W[a,np.array(ix)[first]]=w
 W[a,np.array(ix)[first+1]]=1-w
 W[~hit.any(1)]=np.nan
 return W
targets=[.85,.75,.95]
def train():
 assert sha('protocol.md')==Path('protocol.sha256').read_text().split()[0]
 x,n=sample('dev');t=x.mean((0,1))[None];out={}
 print(pd.DataFrame(t[0,:,:2],index=n).round(4).T.to_string())
 for target in targets:
  out[str(target)]={}
  for g in sets:
   w=mix(t,g,target)[0]
   out[str(target)][g]=None if np.isnan(w).any() else {k:float(v) for k,v in zip(keys,w) if v}
 print(out)
 doc=dict(weights=out,input_hashes={str(f):sha(f) for f in [Path('protocol.md'),Path('analysis.py'),Path('replay.py'),Path('independent.py'),*sorted(Path('dev').glob('*.gz'))]})
 with open('lock.json','x') as f:json.dump(doc,f,indent=2,allow_nan=False)
if __name__=='__main__':train()
