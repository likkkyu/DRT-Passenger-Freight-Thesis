from pathlib import Path
import json,sys
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def pairing(m,a,b,level=.95):
 delta=m.loc[a]-m.loc[b]
 assert not delta.isna().any().any()
 n=len(delta)
 idx=np.random.default_rng(261221830).integers(n,size=(20000,n))
 samples=delta.to_numpy()[idx].mean(1)
 l,h=np.quantile(samples,[(1-level)/2,(1+level)/2],axis=0)
 return pd.DataFrame(dict(delta=delta.mean(),lo=l,hi=h,win=(delta>1e-7).sum(),tie=(delta.abs()<=1e-7).sum(),loss=(delta< -1e-7).sum()))
def train():
 data=[]
 for arm in ['base_1234','base_4321','base_8765','low_1234','high_1234','new_1234']:
  dest=D/arm
  for i in range(64):
   b=read(dest/f'b{i:02d}.json')
   assert len(b['rows'])==4 and np.isfinite([b['loss'],b['norm']]).all()
   for j,r in enumerate(b['rows']):
    assert abs(r['objective']-b['j'][j])<.02
    data.append(dict(name=arm,step=i,loss=b['loss'],norm=b['norm'],clip=b['norm']>1,**r))
 frame=pd.DataFrame(data)
 print(frame.groupby('name').agg(mean_completed=('completed','mean'),clip=('clip','mean'),min_norm=('norm','min'),median=('norm','median'),max_norm=('norm','max'),max_err=('err','max')))
 print(frame.groupby(['name',frame.step//16]).completed.mean().unstack())
 for arm in ['low','high','new']:
  z=frame[frame.name=='base_1234'].actions.tolist()
  t=frame[frame.name==arm+'_1234'].actions.tolist()
  print(arm,'sampled trajectories changed',sum(a!=b for a,b in zip(z,t)))
def evaluate(folder,count,labels,stage):
 rows=[]
 for i in range(count):
  for label in labels:
   r=read(D/folder/f'{i:02d}_{label}.json')
   v=r[stage]
   rows.append(dict(name=label,arm=label.split('_')[0],scene=i,seconds=r['seconds'],late=v is None,iterations=r.get('iterations',0),**(v or dict(pax=0,cargo=0,completed=0,vehicles=0,energy=0))))
 data=pd.DataFrame(rows)
 metrics=['pax','cargo','completed','vehicles','energy','seconds','iterations','late']
 print(folder,stage,len(rows),'max_error',data.err.max())
 print(data.groupby('name')[metrics].mean())
 m=data.groupby(['arm','scene'])[metrics].mean()
 print(m.groupby(level=0).mean())
 if folder=='test_work':
  print('base-zero',pairing(m,'base','zero',.975 if stage=='raw' else .95))
  for b in ['nearest','insertion']:
   print('base-'+b,pairing(m,'base',b))
 if folder=='validation_raw':
  s=data.groupby(['name','scene'])[metrics].mean()
  for arm in ('new','low','high'):
   print(arm,pairing(s,arm+'_1234','base_1234').iloc[:3])
 if folder=='test_time':
  print('fallbacks',sum(read(f).get('fallback',False) for f in (D/folder).glob('*.json')))
  print('timeouts',data.late.sum())
def bridge():
 rows=[]
 for i in range(64):
  group=read(D/'bridge'/f'{i:02d}.json')
  assert len(group)==14
  for label,r in group.items():
   arm=label.split('_')[0]+'_'+label.split('_')[-1]
   rows.append(dict(arm=arm,scene=i,**r))
 frame=pd.DataFrame(rows)
 metrics='passenger_requests accepted unplanned breach cargo_shared cargo_extra extra_ontime trips added increment_km increment_energy extra_km'.split()
 m=frame.groupby(['arm','scene'])[metrics].mean()
 print('bridge',m.groupby(level=0).mean().to_string())
 for a,b in [('base_5','deadline_5'),('base_5','zero_5'),('deadline_5','deadline_None'),('base_5','base_None')]:
  print(a,b,pairing(m,a,b).iloc[3:9].to_string())
 print('any protected breach',frame[frame.arm.str.endswith('_5')].breach.sum())
 print('unplanned scenes',int((m.loc['deadline_5'].unplanned>0).sum()))
if __name__=='__main__':
 pd.set_option('display.width',220)
 pd.set_option('display.max_columns',20)
 labels=[f'{k}_{s}' for k in ('zero','base') for s in (1234,4321,8765)]+['nearest','insertion']
 for what in sys.argv[1:]:
  if what=='train':train()
  if what=='validation':evaluate('validation_raw',32,labels+['low_1234','new_1234','high_1234'],'raw')
  if what=='test':
   for stage in ['raw','final']:evaluate('test_work',64,labels,stage)
  if what=='time':evaluate('test_time',8,labels,'final')
  if what=='bridge':bridge()
