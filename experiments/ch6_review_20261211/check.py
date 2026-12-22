from pathlib import Path
import sys,json,numpy as np,csv
out=Path(__file__).resolve().parent
root=out.parents[1];src=root/'thesis_research_20261107'
sys.path.insert(0,str(src))
from run_dynamic_stochastic_epoch import fingerprints
from audit_dynamic_events import EPS
samples,_=fingerprints(src/'dynamic_stochastic_epoch_formal_20261128/cases.pt')
rows=[]
for i in range(16):
 w=(samples[i]['time_windows'][:,1].double().numpy()-10)*60
 for j in range(30):
  d=json.loads((out.parent/'revision_20261211'/f'scenario_{i}_{j}.json').read_text())
  row=[i,j]
  for name in ['D1-SP','D2-SP']:
   sv={e['node']:e for e in d['results'][name]['log'] if e['event']=='service'}
   cnt=[0,0,0,0]
   for v in sv:
    if v>50 or d['types'][v-1]==1:continue
    a,b=sv[v],sv[v+50];dyn=int(d['rel'][str(v)]>EPS)
    if b['finish']<=360+EPS:
     cnt[dyn]+=1
     if a['start']<=w[v-1]+.006 and b['arrival']<=w[v+49]+.006:cnt[2+dyn]+=1
   row+=cnt+[sum(cnt[2:])]
  rows.append(row)
with open(out/'paired_freight.csv','w') as f:
 c=csv.writer(f);c.writerow(['scene','rep']+[k+'_'+x for k in ['D1','D2'] for x in ['opening','dynamic','opening_ok','dynamic_ok','all_ok']]);c.writerows(rows)
x=np.array(rows)[:,2:];print('totals',x.sum(0))
rng=np.random.default_rng(261211);s=rng.integers(16,size=(10000,16,1));r=rng.integers(30,size=(10000,16,30))
for z in (x[:,5:]-x[:,:5]).T:
 z=z.reshape(16,30);print('total mean CI scene +/-/=',z.sum(),z.mean(),np.percentile(z[s,r].mean((1,2)),[2.5,97.5]),[(np.sign(z.sum(1))==q).sum() for q in [1,-1,0]])
a,b=[np.loadtxt(out.parent/'ch6_20261211'/f,delimiter=',',skiprows=1) for f in ['margins.csv','paired.csv']]
b=b[b[:,1]==.2]
for h in [0,5,10]:
 v=a[a[:,2]==h];assert np.array_equal(v[:,:2],b[:,[0,2]])
 p=8*v[:,5]-v[:,6]-13.4*(v[:,9]-b[:,10])
 print('margin,mean,loss,tie,gain,p05,late,freight',h,p.mean(),sum(p< -1e-6),sum(abs(p)<=1e-6),sum(p>1e-6),np.percentile(p,5),v[:,11].sum(),v[:,5].sum())
rng=np.random.default_rng(261211);s=rng.integers(32,size=(10000,32,1));r=rng.integers(30,size=(10000,32,30))
P={}
for h in [0,5,10]:
 v=a[a[:,2]==h];P[h]=8*v[:,5]-v[:,6]-13.4*(v[:,9]-b[:,10])
for h in [0,10]:
 z=(P[5]-P[h]).reshape(32,30)
 print('5 vs',h,z.mean(),np.percentile(z[s,r].mean((1,2)),[2.5,97.5]))
