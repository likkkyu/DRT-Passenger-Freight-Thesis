"""Recompute the key contrasts from the archived results, independently of analyze.py."""
from pathlib import Path
import csv,gzip,numpy as np
p=Path(__file__).resolve().parent
rows={}
with gzip.open(p/'runs.csv.gz','rt') as file:
 for x in csv.DictReader(file):
  if int(x['lead'])==5:continue
  k=x['arm']+'r'+x['reserve']+'b'+x['lead']
  if k not in ['A1r0b0','B1r0b0','B1r0b-1','B2r10b-1','B2r10b0','B3r20b-1','B3r20b0']:continue
  rows.setdefault(k,{})[int(x['scene']),int(x['rep'])]=[float(x[j]) for j in ('overtime','trip','cargo','both','km','paxok','pax')]
z={k:np.array([v[i] for i in sorted(v)]).reshape(32,30,7) for k,v in rows.items()}
def net(a,l):
 d=z[a+'b'+l];base=z['B1r0b'+l]
 return np.stack([d[:,:,3],8*d[:,:,2]-(d[:,:,4]-base[:,:,4])-13.4*(d[:,:,0]-base[:,:,0])],axis=-1)
b2,b3=[net(k,'0') for k in ['B2r10','B3r20']]
diff=np.concatenate([b2,b2-net('B2r10','-1'),b3,b3-net('B3r20','-1')],axis=2)
rng=np.random.default_rng(261212)
ii=rng.integers(32,size=(10000,32,1));out=[]
for j in range(0,len(ii),100):
 i=ii[j:j+100];r=rng.integers(30,size=(100,32,30))
 total=diff[i,r].mean(axis=(1,2))
 a,b=[z[k][i,r,:2].sum(axis=(1,2)) for k in ['A1r0b0','B1r0b0']]
 out.append(np.c_[total,100*(b[:,0]/b[:,1]-a[:,0]/a[:,1])])
a,b=z['A1r0b0'].sum((0,1)),z['B1r0b0'].sum((0,1))
res=np.c_[np.r_[diff.mean((0,1)),100*(b[0]/b[1]-a[0]/a[1])],np.percentile(np.vstack(out),[2.5,97.5],axis=0).T]
raw={(v['contrast'],v['metric']):[float(v[k]) for k in ['value','low','high']] for v in csv.DictReader((p/'intervals.csv').open())}
keys=[(a+s,k) for a in ['B2r10b0','B3r20b0'] for s in ['','-original'] for k in ['both','full']]+[('B1r0-A1r0b0','tripPct')]
assert np.allclose(res,[raw[k] for k in keys],atol=1e-10,rtol=0)
for key,v in zip(keys,res):print(*key,*v.round(8))
