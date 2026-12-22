from pathlib import Path
from study import data,write,qt,fmean
import sys,csv
import numpy as np
t=Path(sys.argv[1]);c=[x['i']for x in data()['scenes']]
def read(file):return list(csv.DictReader((t/(file+'.csv')).open(encoding='utf-8-sig')))
rr=read('checked');chg=read('changes'); rows=[];out=[];pairs=[]
draws=np.random.default_rng(261210).integers(32,size=(20000,32))
assert draws.astype('uint8').tobytes()==(Path(__file__).parent/'draws.bin').read_bytes()
for key in ['5_999_0','5_999_1','5_5_1','0_0_1']:
 z=[x for x in rr if x['policy']==key];a={}
 for l in [50,75,100]:
  sub=[x for x in z if int(x['level'])==l];n=len(sub)//32
  a[l]={k:np.array([float(r[k])for r in sub]).reshape(32,n) for k in sub[0] if k!='policy'}
  d=a[l]
  assert np.all(d['scene']==np.array(c)[:,None]) and np.all(d['rep']==np.arange(n))
  total={k:v.sum(0)for k,v in d.items()}
  assert set(total['passengers'])=={958}and set(total['trips'])=={171}
  row=dict(key=key,level=l)
  for k in 'orders done ok over5 shared'.split():row[k]=total[k].mean()
  for k in 'km delay ride'.split():row[k]=d[k].mean()
  for k in ['done','ok']:row[k+'rate']=(100*total[k]/total['orders']).mean()
  rows.append(row)
  print(*[f'{v:.3f}' if isinstance(v,float)else v for v in row.values()])
 for k in ['done','ok','km','over5','ride']:
  v=a[100][k]-a[50][k].mean(1,keepdims=True)
  lo,hi=np.quantile(v[:,0][draws].mean(1),[.025,.975])
  out.append(dict(key=key,metric=k,mean=v.mean(),lo=lo,hi=hi))
  if k in ['done','ok']:
   print(k,'%.4f [%.4f, %.4f]'%(v.mean(),lo,hi))
   x,y,w=[a[l][k].sum(0)for l in (50,75,100)]
   print('up,fracdown,minmax',sum((x<y)&(y<w)),sum((x/a[50]['orders'].sum(0)>y/a[75]['orders'].sum(0))&(y/a[75]['orders'].sum(0)>w/629)),x.min(),x.max())
 items=[r for r in chg if r['policy']==key]
 u={k:sum(int(r[k])for r in items)/30 for k in ['gain','lost','gain_ok','lost_ok','new_demand_ok','lost_late']}
 assert abs(u['gain_ok']-u['lost_ok']-(rows[-1]['ok']-rows[-3]['ok']))<1e-7
 print(u)
 pairs.append(dict(policy=key,**u))
write(t/'summary.csv',rows);write(t/'intervals.csv',out);write(t/'tally.csv',pairs)
