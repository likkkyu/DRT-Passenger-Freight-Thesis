from pathlib import Path
import numpy as np, pandas as pd, torch, hashlib, json
g=Path(__file__).resolve().parent;e=g.parent;h=e/'degree_review_20261212'
def verify(path,ref,header):
 data=path.read_bytes()
 blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
 assert blob==ref
 df=pd.read_csv(path,header=header)
 print(path.name,df.shape,'git blob',blob,'sha256',hashlib.sha256(data).hexdigest())
 return df
t=verify(e/'real_demand_calibration_20261126/shenzhen_taxi_sample.csv','2721012b8ac9aed154cce2b5d6730eefef544546',None)
assert t.shape==(544999,6) and t[0].nunique()==180 and t[1].str.fullmatch(r'\d+:\d+:\d+').all()
s=verify(e/'cost_boundary_20261212/source/sz_speed.csv','9f6331326e34f1e323b84fb91b781250c77a232c',0)
assert s.shape==(2976,156) and s.columns.str.isnumeric().all()
v=s.values.reshape(31,96,-1)[:,40:64,:]
good=(v[:21]>0).mean((0,1))>=.9
n=(v[21:,:,good]>0).sum(2).min()
print('taxi IDs',t[0].nunique(),'zero share',np.mean(s.values==0),'roads',good.sum(),'min valid',n)
assert good.sum()==93 and n==82
f=e/'action_ranking_20261202/formal'
for j,path in enumerate([f/'cases.pt',e/'p0_20261207/road.pt',e/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt']):
 data=torch.load(path,map_location='cpu',weights_only=True)
 if isinstance(data,dict):data=data['data']
 if j==1:data=data[1:]
 rows=[]
 for d in data:
  w=d['time_windows'].double().numpy()*60
  if j:tm=d['road_travel_time_matrix_hours'].double().numpy()[1:51,51:101].diagonal()*60
  else:
   xy=d['loc'].double().numpy();tm=np.linalg.norm(xy[:50]-xy[50:],axis=1)*24
  width=w[:50,1]-w[:50,0]
  pred=np.minimum(960,w[:50]+3+tm[:,None]+np.stack([np.zeros(50),width],axis=1))
  rows.append(np.c_[d['node_type'][:50].reshape(-1).numpy(),width,pred-w[50:],pred[:,1]==960])
 a=np.vstack(rows)
 assert np.abs(a[:,2:4]).max()<.00008 and np.max(abs(a[:,1]-60))<.0001
 print(path.name,len(data),len(a),'passenger',sum(a[:,0]==1),'width',np.unique(a[:,1].round(3))[:6],'max errors min',np.abs(a[:,2:4]).max(0),'clipped',a[:,4].sum(),'off',sum(np.abs(a[:,2:4]).max(1)>.006))
z=json.loads(next(e.parent.glob('deliverables/学位*/第三章复核/共同场景结果.json')).read_text())
assert z['case_sha256']==hashlib.sha256((f/'cases.pt').read_bytes()).hexdigest()
cfg=json.loads((f/'protocol.json').read_text())['config']
assert cfg['ALPHA_REJECT']==575
r=pd.DataFrame([x[k] for x in z['rows'] for k in ['initial','final']])
res=r.objective-575*(50-r.completed)
err=res-r.energy/98.93025535345078-2.5*(r.passenger_delay_cost/576.4865581989288+r.cargo_delay_cost/42.86428897175938)-r.vehicles/3
print('3-2',len(r),'Pmax',r.passenger_delay_cost.max(),'non-reject range',res.min(),res.max(),'J error',abs(err).max())
assert len(r)==320 and r.passenger_delay_cost.max()==0 and abs(err).max()<1e-6
u=.8576*np.array([94,92,98,104])/100+np.array([75,152,211,242])/1000
print('km',u,u.mean())
l=pd.read_csv(h/'levels.csv').set_index(['arm','reserve'])
c=pd.read_csv(h/'time_cost.csv').set_index(['arm','r'])
for key,fees,hours in [(('B3',20),[13.4],[0,10]),(('B2',10),[0,13.4,26.8],[0])]:
 a=l.loc[key];q=c.loc[key];ot=a.overtime-l.loc[('B1',0)].overtime
 assert abs(q.km+13.4*ot-a.cost)<1e-7
 for fee in fees:
  for hour in hours:
   cost=q.km*u+fee*ot+hour*q.duration/60
   print(key,'OT fee',fee,'hour',hour,'mean break-even full/double',cost.mean()/a.cargo,cost.mean()/a.both,'full range',cost.min()/a.cargo,cost.max()/a.cargo)
