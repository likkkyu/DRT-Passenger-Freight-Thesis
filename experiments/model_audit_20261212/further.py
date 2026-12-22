from audit_dynamic import *
import itertools
packs=[load(exp/'action_ranking_20261202/formal/cases.pt'),load(exp/'p0_20261207/road.pt')[1:],load(road),load(src/'dynamic_equal_epoch_budget_20261127/cases.pt'),load(src/'dynamic_stochastic_epoch_formal_20261128/cases.pt')]
for idx,grp in enumerate(packs):
 margins=[];slack=[];tw=[];cap=[];gate=[];first=[]
 for i,q in enumerate(grp):
  km,m,w,p,f=arrays(q)
  if idx>=3:
   rel,dead=flow((km,m,w,p,f),[27112732,28112832][idx-3]+i);gate.extend(dead[j]-rel[j] for j in rel if rel[j])
  for j in range(1,51):
   first.append(w[j,0]-m[0,j]);tw.append(w[j,1]-w[j,0])
   if f[j]:cap.append(f[j])
   if not p[j]:continue
   margins.append(w[j+50,1]-min(357,w[j,1]+3+min(70,m[j,j+50]+30)))
   slack.append(w[j+50,0]-min(360,w[j,0]+3+m[j,j+50]))
 print(idx,'pickup width',min(tw),max(tw),'max cargo',max(cap),'passenger deadline margin',min(margins),'drop lo max |error|',max(map(abs,slack)),'first',min(first),'min/max answer',min(gate or [0]),max(gate or [0]))
print('exhaustive',sum(all(r.index(j)<r.index(j+4) for j in range(1,5)) and max(r.index(j+4)-r.index(j) for j in (1,3))<=5 for r in itertools.permutations(range(1,9))))
a=read(exp/'ch4_factorial_20261211/runs.json');old=Counter()
for t,u in zip(a[::4],a[2::4]):
 A,B,C=[{v for seq in rs for v in seq if v in t['cargo']} for rs in [t['routes'],u['routes'][:len(t['ref'])],u['routes'][len(t['ref']):]]]
 old.update(dict(initial=len(A),stay=len(A&B),transfer=len(A&C),exit=len(A-B-C),enter=len((B|C)-A),added=len(C)))
print('4 flows',old)
z=[];r=load(road)
for i in range(128):
 d=read(exp/f'shenzhen_low_carbon_20261119/matched_formal_20261126/instance_{i:03}.json')
 a=arrays(r[i]);m=a[0];ids=d['matched_orders'];n=len(ids);pair=[]
 for tag in ('separated','shared'):
  rr=[[ids[(v-1)%n]+1+50*(v>n) for v in seq] for seq in d['matched'][tag]['routes']]
  ride=np.mean([t for b,t in replay(a,rr)[1].values()]);D=L=F=0
  for seq in rr:
   P=G=0
   for u,v in zip([0]+seq,seq+[0]):
    P+=a[3][u];G+=a[4][u];D+=m[u,v];L+=m[u,v]*P*65/10000;F+=m[u,v]*G/10000
  pair.append([ride,D,L,F])
 z.append(pair)
t=np.array(z);print('4-4',t.mean(0),sum(t[:,0,0]<t[:,1,0]),sum(t[:,0,1]>t[:,1,1]))
ratios=[]
for p,f in itertools.product([0,.5,1,2],repeat=2):
 h,k=t.mean(0)[:,1:]@[1,p,f];ratios.append(1-k/h)
print('sensitivity',min(ratios),max(ratios))
D=read(exp/'ch4_20261210/joint.json')
print('max violations check')
for k in range(8):
 dif=0
 for j in range(0,len(D),8):
  group=D[j:j+8];b,h=group[k]['b'],group[k]['h']
  ok=[x for x in group if x['maxima'][0]<=b+.006 and x['maxima'][1]<=h+.006]
  best=max(ok,key=lambda x:x['cargo']);i=best['scene']
  if any(x['cargo']==best['cargo'] and replay(arrays(r[i]),x['routes'])[0]['energy']+1e-7<replay(arrays(r[i]),best['routes'])[0]['energy'] for x in ok):dif+=1
 print(k,dif)
