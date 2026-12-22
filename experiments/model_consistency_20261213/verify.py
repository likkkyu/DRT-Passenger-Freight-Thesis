"""Check every attainable per-vehicle subset and independently combine vehicle solutions.
Read archived road data and replay every witness without a routing-library call."""
import sys,itertools,json,torch,pandas as pd,numpy as np
from pathlib import Path
h=Path(__file__).resolve().parent;e=h.parent
base=e/'drt_energy_20261202/formal'
pool=torch.load(e/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt',weights_only=True,map_location='cpu')['data']
greedy={(v['scene'],v['lim']):v['routes'] for v in json.loads((e/'thesis_review_20261213/shift.json').read_text()) if v['mode']=='both'}
A=json.loads((h/'gap.json').read_text())
B={};calls=0
for line in (h/'independent.txt').read_text().splitlines():
 i,k,m,n,num,*lst=map(int,line.split());calls+=n
 z=dict(zip(lst[::2],lst[1::2]));assert len(z)==num and not (i,k,m) in B
 B[i,k,m]=z
assert len(B)==684 and len(A)==128
print('forward recursion',calls,'visits',len(B),'trip evaluations')
def run(q,r,seq):
 assert [v for v in seq if pax[v]]==r and len(set(seq))==len(seq)
 assert len(seq)>=8 and len(seq)%2==0
 depart=max(0.,win[r[0]][0]-tt[0,r[0]])
 t=depart;u=0;km=0.;active={};st={};load=0;goods=set();ok=0;distjoint=0.;wait=0.
 for v in seq:
  if any(pax[m] for m in active) and any(not pax[m] for m in active):distjoint+=dist[u,v]
  km+=dist[u,v];ar=t+tt[u,v];t=max(ar,win[v][0]);wait+=t-ar;st[v]=t
  if v<=50:
   assert t<=win[v][1]+tol+1e-9
   active[v]=t
  else:
   j=v-50;pick=active.pop(j)
   if pax[j]:assert t-pick-3<=min(70,tt[j,v]+30)+tol+1e-9
   else:goods.add(j);ok+=int(ar<=win[v][1]+tol)
  assert len(active)<=6 and sum(P[m] for m in active)<=15 and sum(F[m] for m in active)<=20
  u=v;t+=3
 km+=dist[u,0];ret=t+tt[u,0]
 assert ret<=min(360,depart+180)+tol+1e-9 and not active
 if q is not None:
  assert ret<=q['ret']+tol+1e-9
  for v in r:
   if v>50:continue
   assert st[v]-q['st'][v]<=lim+tol+1e-9
   assert (st[v+50]-st[v])-(q['st'][v+50]-q['st'][v])<=lim+tol+1e-9
 return dict(st=st,km=km,goods=goods,ok=ok,ret=ret,waiting=wait)
summ=[];dif=[];checks=0
for ann in A:
 i,lim,tol=ann['scene'],ann['lim'],ann['tol'];m=int(lim>0)+2*int(tol==0)
 raw=pool[i];tt=raw['road_travel_time_matrix_hours'].double().numpy()*60
 dist=raw['road_distance_matrix_km'].double().numpy()
 P=np.r_[0,np.rint(raw['demand_passenger'].double().numpy()*15)]
 F=np.r_[0,np.rint(raw['demand_cargo'].double().numpy()*20)]
 pax=[False]+[v==1 for v in raw['node_type'].tolist()]
 win=[[0,360]]+(raw['time_windows'].double().numpy()*60-600).tolist()
 s=json.loads((base/f'scene_{i:03}.json').read_text())['pax'];ids=s['keep']
 ref=[[ids[(v-1)%len(ids)]+1+50*(v>len(ids)) for v in q] for q in s['routes']]
 assert len(ref)==len(ann['trips'])==len(ann['witness'])==len(ann['timely_witness'])
 options=[];witness=set();other=set();old=set();possible=set()
 ok=ok2=prior=added=before=0
 for k,r in enumerate(ref):
  p0=run(None,r,r)
  bc=B[i,k,m];combo={}
  for entry in ann['trips'][k]['sets']:
   v=run(p0,r,entry['route']);checks+=1
   assert abs(entry['back']-v['ret'])<1e-7 and v['goods']==set(entry['goods']) and v['ok']==entry['ontime']
   combo[sum(1<<(a-1) for a in v['goods'])]=v['ok']
   possible.update(v['goods'])
  assert combo==bc,(i,k,m,combo,bc)
  options.append(bc)
  v=run(p0,r,ann['witness'][k]);z=run(p0,r,ann['timely_witness'][k])
  assert witness.isdisjoint(v['goods']) and other.isdisjoint(z['goods'])
  witness.update(v['goods']);other.update(z['goods'])
  ok+=v['ok'];ok2+=z['ok'];added+=v['km']-p0['km']
  if tol:
   t=run(p0,r,greedy[i,lim][k])
   assert old.isdisjoint(t['goods']);old.update(t['goods']);prior+=t['ok'];before+=t['km']-p0['km']
   if v['goods']!=t['goods']:
    dif.append([i,lim,k,sorted(t['goods']),sorted(v['goods']),round(t['km']-p0['km'],6),round(v['km']-p0['km'],6),t['ok'],v['ok']])
 # Brute-force product instead of the first program's subset recursion.
 ans=set();best=timely=atbest=0
 for selected in itertools.product(*[list(b.items()) for b in options]):
  mask=0;count=0
  for v,nt in selected:
   if mask&v:break
   mask|=v;count+=nt
  else:
   ans.add(mask)
   best,atbest=max((best,atbest),(mask.bit_count(),count))
   timely=max(timely,count)
 assert len(ans)==ann['reachable']
 assert best==ann['max_count']==len(witness) and timely==ann['max_ontime']==ok2 and atbest==ann['ontime_at_max']==ok
 summ.append([i,lim,tol,ann['screen'],len(possible),len(old) if tol else None,prior if tol else None,best,timely,atbest,len(ans),before if tol else None,added])
assert checks==sum(map(len,B.values()))
print('all subset counts, optimal timely counts, and feasible witnesses agree',checks)
a=pd.DataFrame(summ,columns='scene lim tol screen possible base baseok maximum timely timely_at_max sets greedy_km witness_km'.split())
a.to_csv(h/'results.csv',index=False)
b=pd.DataFrame(dif,columns='scene lim trip old new oldkm newkm oldok newok'.split())
b.to_csv(h/'changed.csv',index=False)
x=a[a.tol>0].copy();x['gap']=x.maximum-x.base;x['okgap']=x.timely-x.baseok
x['attained']=x.gap==0;x['positive']=x.maximum>0;x['basepos']=x.base>0;x['pos_hit']=x.attained&x.positive
print(x.groupby('lim').sum().to_string());print(x[x.gap>0].to_string(index=False));print(b.to_string(index=False))
assert (x.gap>=0).all() and (x.okgap>=0).all()
assert np.array_equal(a[a.tol==0][['scene','lim','maximum','timely']].to_numpy(),x[['scene','lim','maximum','timely']].to_numpy())
