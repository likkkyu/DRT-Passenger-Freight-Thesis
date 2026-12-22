from audit_dynamic import *
root=src/'dynamic_equal_epoch_budget_20261127'
out=[]
for label,data,seed in [('synthetic',load(root/'cases.pt'),27112732),('shenzhen_gps',load(exp/'real_demand_calibration_20261126/formal_cases/cases.pt'),2026112613)]:
 for i,s in enumerate(data):
  km,m,w,p,f=arrays(s);a=(km,km*2.4,w,p,f);rel,dead=flow(a,seed+i)
  x=read(root/f'{label}_{i:03}.json')
  for row in x['results']:
   arm=row['label'];b=row['budget_seconds'];y=audit(a,rel,dead,0,0,0,arm,row,None,budget=b)
   out.append(dict(dataset=label,scene=i,budget=b,arm=arm,**y))
g=pd.DataFrame(out);g.to_csv('history_dynamic.csv',index=False)
h=g.pivot_table(index=['dataset','budget'],columns='arm',values='dyn');print(len(g),h,h['D2-SP']-h['D1-SP'])
pool=load(road);old=[];pax=0
for x in read(exp/'ch4_factorial_20261211/runs.json')[::4]:
 i=x['scene'];a=arrays(pool[i]);base=replay(a,x['ref'])[1]
 before=read(exp/f'drt_energy_20261202/formal/scene_{i:03}.json')['pax'];ids=before['keep'];n=len(ids)
 assert x['ref']==[[ids[(v-1)%n]+1+50*(v>n) for v in r] for r in before['routes']]
 pax+=len(base)
 for k,y in read(exp/f'drt_pickup_promise_20261203/formal/scene_{i:03}.json').items():
  score,p,g,*_=replay(a,y['shared']['routes']);check(score,y['shared']['cost']);assert len(g)==y['cargo']
  assert k=='None' or diff(base,p)[:,0].max()<=int(k)+.006001
  old.append([k,len(g)])
print(pax,pd.DataFrame(old).groupby(0).mean())
for arch in ['drt_energy_20261202/formal','shenzhen_low_carbon_20261119/matched_formal_20261126','p0_20261207/road_results']:
 u=read(exp/arch/'protocol.json')
 for k,v in u.get('sources',{}).items():
  path=exp.parent/k
  if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=v:print(arch,'mismatch',k)
q=read(exp/'p0_20261207/road_results/protocol.json')
assert q['source']==hashlib.sha256((exp/'p0_20261207/road.py').read_bytes()).hexdigest()
for m in q['lock']['models']:
 path=exp.parent/m['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==m['checkpoint_sha256']
print('3 locked road checkpoint hashes OK')
