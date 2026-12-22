from pathlib import Path
import itertools,csv,numpy as np
out=Path(__file__).resolve().parent
read=lambda f:np.loadtxt(out.parent/f,delimiter=',',skiprows=1)
a=read('ch6_20261211/margins.csv');b=read('ch6_20261211/paired.csv');b=b[b[:,1]==.2]
c=read('ch7_20261211/alpha.csv')
plans={'P':np.zeros((960,4))}
for h in [0,5,10]:
 v=a[a[:,2]==h];assert np.array_equal(v[:,:2],b[:,[0,2]])
 plans['M'+str(h)]=np.column_stack([v[:,5],v[:,6],v[:,9]-b[:,10],v[:,11]])
for h in [0,5,10,20]:
 v=c[c[:,1]==h/100];assert np.array_equal(v[:,[0,2]],b[:,[0,2]])
 m=np.column_stack([v[:,4],v[:,5]-b[:,7],v[:,8]-b[:,10],v[:,10]])
 if not h:assert np.allclose(m,plans['M0'])
 else:plans['A'+str(h)]=m
turn=read('revision_20261211/alpha.csv')
for h in [5,10,20]:
 v=turn[turn[:,1]==h/100]
 assert np.array_equal(v[:,[0,2]],b[:,[0,2]])
 plans['T'+str(h)]=np.column_stack([v[:,4],v[:,5]-b[:,7],v[:,8]-b[:,10],v[:,10]])
rates={'P':100*b[:,10].sum()/b[:,4].sum()}
for name,x in plans.items():
 rates[name]=100*(x[:,2]+b[:,10]).sum()/b[:,4].sum()
ride={'P':100*b[:,9].sum()/b[:,3].sum()}
for h in [0,5,10]:ride['M'+str(h)]=100*a[a[:,2]==h,8].sum()/b[:,3].sum()
for key,v in [('T',turn),('A',c)]:
 for h in [5,10,20]:ride[key+str(h)]=100*v[v[:,1]==h/100,7].sum()/b[:,3].sum()
print('risk',rates,ride)
import json
(out/'risk.json').write_text(json.dumps({k:[rates[k],ride[k]] for k in plans}))
diff=((plans['T5']-plans['M5'])@[8,-1,-13.4,0]).reshape(32,30)
rng=np.random.default_rng(261212)
ii=rng.integers(32,size=(10000,32,1));jj=rng.integers(30,size=(10000,32,30))
print('paired',diff.mean(),np.percentile(diff[ii,jj].mean((1,2)),[2.5,97.5]))
with open(out/'prices.csv','w') as f:
 w=csv.writer(f);w.writerow('price kmCost overtimeCost lateCost plan mean loss zero gain p05 lossIfDelivered deliveredRuns breakeven best'.split())
 for params in itertools.chain(itertools.product([4,6,8,10,12],[.5,1,1.5],[0,10,20,30,50],[0,2,5,10]),[(8,1,13.4,0)]):
    price,k,o,l=params
    vals={name:redacted@example.org([price,-k,-o,-l]) for name,x in plans.items()}
    best=max(z.mean() for z in vals.values())
    for name,z in vals.items():
        loaded=plans[name][:,0]>0
        data=[*params,name,z.mean(),(z< -1e-6).mean(),(abs(z)<=1e-6).mean(),(z>1e-6).mean(),np.percentile(z,5),(z[loaded]< -1e-6).mean() if loaded.any() else '',loaded.sum(),price-z.mean()/plans[name][:,0].mean() if loaded.any() else '',int(z.mean()>=best-1e-6)]
        w.writerow(data)
        if params==(8,1,13.4,0):print(name,*[round(q,4) if q!='' else '-' for q in data[5:]])
