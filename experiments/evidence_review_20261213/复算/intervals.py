"""可选。用 NumPy 从原样本直接重抽两层配对差，不读取论文表或先前置信区间。"""
from pathlib import Path
import numpy as np,csv,gzip
folder=Path(__file__).resolve().parent
data={}
with gzip.open(folder/'observations.csv.gz','rt',encoding='utf-8') as f:
 for r in csv.DictReader(f):
  if r['reserve']!='0' or r['arm'] not in ('B2','B3'):continue
  q,d,km,ot=map(float,[r[c] for c in ['cargo','both','km','overtime']])
  data[(int(r['scene']),int(r['rep']),r['arm'])]=np.array([q,d,8*q-km-13.4*ot,8*d-km-13.4*ot])
scenes=sorted(set(k[0] for k in data));assert len(scenes)==32 and len(data)==1920
delta=np.array([[data[i,j,'B3']-data[i,j,'B2'] for j in range(30)] for i in scenes])
rng=np.random.default_rng(261212)
idx=rng.integers(32,size=(10000,32,1))
vals=[]
for b in range(0,10000,100):
 rep=rng.integers(30,size=(100,32,30))
 vals.append(delta[idx[b:b+100],rep].mean(axis=(1,2)))
out=np.c_[delta.mean(axis=(0,1)),np.percentile(np.concatenate(vals),[2.5,97.5],axis=0).T]
print('NumPy',np.__version__,'B3−B2 每次回放的均值差及两层配对95%区间')
for k,a in zip(['交付','双窗达标','交付结算','双窗结算'],out):print(k,*a)
assert np.allclose(out.round(3),[[-.115,-.223,-.014],[-.025,-.111,.064],[-.064,-1.176,.987],[.653,-.756,2.122]])
