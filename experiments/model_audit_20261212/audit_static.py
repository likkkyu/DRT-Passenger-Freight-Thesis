from explore import *
import numpy as np,pandas as pd,torch,hashlib
from scipy.spatial.distance import cdist
from functools import lru_cache
from collections import Counter
road=exp/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt'
src=exp.parent/'thesis_research_20261107'
aff=read(exp/'sz_time_20261212/affine.json')
def load(p):
 x=torch.load(p,weights_only=True,map_location='cpu')
 return x if isinstance(x,list) else x['data']
def arrays(d):
 x={k:v.numpy().astype('d') for k,v in d.items() if torch.is_tensor(v)}
 w=np.vstack([[10,16],x['time_windows']])*60-600
 p=np.r_[0,x['demand_passenger']*15];f=np.r_[0,x['demand_cargo']*20]
 assert np.allclose(p,np.rint(p)) and np.allclose(f,np.rint(f))
 assert np.allclose(p[1:51],-p[51:]) and np.allclose(f[1:51],-f[51:])
 assert np.array_equal(abs(p[1:])>0,x['node_type']==1)
 if 'road_distance_matrix_km' in x:
  km=x['road_distance_matrix_km'];tm=x['road_travel_time_matrix_hours']*60
  assert np.allclose(tm,km*2.4)
 else:
  z=np.vstack([x['depot'],x['loc']]);km=cdist(z,z)*10;tm=km*2.4
 return km,tm,w,p,f
def calibrated(km):
 c,s=aff['full'];return km*(s+c/np.clip(km,*aff['coverage']))
def replay(a,rs,tm=None,cap=20,bound=False,n=50):
 km,raw,w,p,f=a
 if tm is None:tm=raw
 assert 0<len(rs)<=9
 used=set();pax={};goods=set();E=D=P=F=viol=soft=slack=0;mx=0
 for r in rs:
  assert len(r)>=8 and len(r)%2==0
  u=0;t=dep=max(0,w[r[0],0]-tm[0,r[0]]);live={};L=G=0
  for v in list(r)+[0]:
   E+=km[u,v]*.18*(1+(65*L+G)/1e4);D+=km[u,v]
   t+=tm[u,v];u=v
   if v==0:break
   assert 1<=v<=100 and v not in used
   used.add(v);arr=t;t=max(t,w[v,0])
   L+=p[v];G+=f[v];mx=max(mx,G)
   assert -.0001<=L<=15.0001 and -.0001<=G<=cap+.0001
   if v<=50:
    live[v]=t;viol+=max(0,t-w[v,1]-.006);slack+=max(0,t+5-w[v,1]);assert len(live)<=6
    if f[v]:goods.add(v)
   else:
    i=v-50;b=live.pop(i);late=max(0,arr-w[v,1])
    if p[v]:
     ride=t-b-3;limit=min(raw[i,v]+30,70)
     viol+=max(0,ride-limit-.006);slack+=max(0,ride+5-limit)
     pax[i]=(b,ride);P+=late
    else:F+=late
   t+=3
  assert not live and abs(L)+abs(G)<.0001
  s=min(360-t,180+dep-t);viol+=max(0,-s-.006);slack+=max(0,10-s)
 if not bound:assert viol<1e-7,viol
 cp=P*.6;cf=.06*F+.12*max(F-30,0)+.18*max(F-60,0);k=len(rs);q=len(used)//2
 J=E/98.93025535345078+2.5*(cp/576.4865581989288+cf/42.86428897175938)+k/3+575*(n-q)
 return dict(objective=J,energy=E,distance=D,passenger_delay_cost=cp,cargo_delay_cost=cf,vehicle_cost=k*20,completed=q,vehicles=k,reject_penalty=575*(n-q),raw_cost=E+cp+cf+20*k+575*(n-q)),pax,goods,viol,slack,mx
def check(x,y):
 for k in x:assert abs(x[k]-y[k])<1e-6,(k,x[k],y[k])
def diff(old,new):
 assert old.keys()==new.keys()
 return np.array([[max(0,b-a) for a,b in zip(old[i],new[i])] for i in sorted(old)])
def main():
 torch.set_num_threads(1)
 S=exp/'action_ranking_20261202/formal/cases.pt'; roads=load(road)
 packs=[load(S),load(exp/'p0_20261207/road.pt'),roads,load(src/'dynamic_equal_epoch_budget_20261127/cases.pt'),load(src/'dynamic_stochastic_epoch_formal_20261128/cases.pt')]
 seen=set()
 for group in packs:
  for z in group:
   h=hashlib.sha256(b''.join(z[key].numpy().tobytes() for key in ['loc','depot','time_windows','node_type'])).hexdigest()
   assert h not in seen;seen.add(h)
 print('distinct',len(seen))
 a,b,r=[[arrays(z) for z in grp] for grp in packs[:3]]
 Z=read(next(exp.parent.glob('deliverables/学位*/第三章复核/共同场景结果.json')))
 assert Z['case_sha256']==hashlib.sha256(S.read_bytes()).hexdigest()
 rec=[]
 for x in Z['rows']:
  for st in ['initial','final']:
   y=replay(a[x['scene']],x[st+'_routes'])[0];check(y,x[st]);rec.append(dict(stage=st,arm=x['arm'].split('_')[0],scene=x['scene'],**y))
 print('3-2',len(rec),pd.DataFrame(rec).groupby(['arm','stage'])[['completed','objective']].mean())
 print('pickup windows',sum((s[3]>0).sum() for s in a),np.unique(np.round(np.concatenate([z[2][1:51,1]-z[2][1:51,0] for z in a]),3)))
 rec=[]
 for i in range(1,33):
  for arm,x in read(exp/f'p0_20261207/road_results/scene_{i:03}.json').items():
   for st in ['initial','final']:
    y,z,*_=replay(b[i],x[st]['routes']);check(y,x[st]['cost'])
    waits=[v[0]-b[i][2][j,0] for j,v in z.items()]
    rec.append(dict(stage=st,arm='net' if arm.isdigit() else arm,scene=i,wait=np.mean(waits),p90=np.percentile(waits,90),ride=np.mean([v[1] for v in z.values()]),wall=x['wall'],**y))
 print('3-3',len(rec),pd.DataFrame(rec).query('stage=="final"').groupby('arm')[['completed','wait','p90','ride','wall']].mean())
 fac=read(exp/'ch4_factorial_20261211/runs.json');base={x['scene']:x['ref'] for x in fac[::4]};assert len(base)==32
 for name in ['ch4_20261210/results','ch4_20261210/joint','verification_20261212/nested','ch4_factorial_20261211/runs']:
  vals=[];rows=read(exp/(name+'.json'))
  for x in rows:
   i=x['scene'];ref=base[i];rs=x['routes'];k=len(ref);u,old,*_=replay(r[i],ref)
   y,z,g,_,_,mx=replay(r[i],rs,cap=x.get('cap',20));de=diff(old,z)
   if 'add' in x:
    assert ref==x['ref'] and (x['add'] or len(rs)==k) and len(rs)-k==x['newtrips']
    for rr,t in zip(ref,rs):
     seq=[v for v in t if r[i][3][v]]
     assert sorted(seq)==sorted(rr) and (x['reorder'] or seq==rr)
    assert np.allclose(de,x['delta']) and de[:,0].max()<=5.0060001 and g<=set(x['cargo'])
    for key,part in [('old',rs[:k]),('new',rs[k:])]:
     assert np.allclose(x[key],[sum(v in g for rr in part for v in rr),sum(r[i][0][l,h] for rr in part for l,h in zip([0]+rr,rr+[0]))])
    assert abs(u['distance']-x['refkm'])<1e-6
   else:
    assert len(g)==x['cargo'] and np.allclose(de.mean(0),x['delay'],atol=1e-7) and (de.max(0)<=[x['b']+.0060001,x['h']+.0060001]).all()
    if 'orders'in x:
     assert g<=set(x['orders']) and len(rs)==k and all([v for v in t if r[i][3][v]]==rr for t,rr in zip(rs,ref))
     assert abs(y['distance']-u['distance']-x['km'])<1e-7 and abs(y['energy']-u['energy']-x['energy'])<1e-7
     assert np.allclose(np.percentile(de,90,axis=0),x['p90'])
   vals.append((len(g),mx,de[:,0].max(),len(rs),len(old)))
  print(name,len(rows),np.mean(vals,0),np.max(vals,0))
 rec=[]
 for i in range(128):
  x=read(exp/f'shenzhen_low_carbon_20261119/matched_formal_20261126/instance_{i:03}.json');ids=x['matched_orders'];n=len(ids)
  for stage in ['all_requests','matched']:
   for arm,y in x[stage].items():
    rs=y['routes']
    if stage=='matched':rs=[[ids[(j-1)%n]+1+50*(j>n) for j in rr] for rr in rs]
    m,z,g,*_=replay(r[i],rs,n=n if stage=='matched' else 50);check(m,y['cost'])
    if stage=='matched':assert len(z)+len(g)==n
    if arm=='separated':assert all(len(set(bool(r[i][3][v]) for v in rr))==1 for rr in rs)
    rec.append(dict(stage=stage,arm=arm,**m))
 print('4-4',len(rec),pd.DataFrame(rec).groupby(['stage','arm'])[['completed','vehicles','energy','distance']].mean())
 root=exp/'sz_replan_20261212';success=Counter();failed=Counter()
 for arm,rep,i,bad,rs in read(root/'seedplans.json'):
  tm=calibrated(r[i][0]) if arm in [1,2,3] else None
  m,z,g,v,_,_=replay(r[i],rs,tm,bound=True)
  de=diff(replay(r[i],base[i])[1],z)
  if arm==3:v+=np.maximum(de[:,0]-5.006,0).sum()
  assert abs(bad-v)<.0001 and len(rs)==len(base[i]) and not g,(i,bad,v)
  (success if v<1e-7 else failed)[arm]+=1
 print('6-14',success,failed)
 for x in read(root/'plans.json'):
  i=x['scene'];tm=calibrated(r[i][0]) if x['arm'] not in ['frozen','old','oldbuf'] else None
  m,z,g,*_=replay(r[i],x['routes'],tm);o,old,*_=replay(r[i],x['ref'],tm)
  assert len(g)==x['n'] and diff(old,z)[:,0].max()<=5.0060001 and len(x['ref'])==len(x['routes']) and all([v for v in t if r[i][3][v]]==rr for t,rr in zip(x['routes'],x['ref']))
 print('6-15 through 18 nominal OK')
if __name__=='__main__':main()
