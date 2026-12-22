"""独立从事件、道路张量与既有承诺表提取供给差额，不导入任何仿真或核查脚本。"""
from pathlib import Path
import numpy as np, pandas as pd, torch
import json,gzip,sys
D=Path('experiments')
S=D/'fleet_supply_20261219'
A=Path(__file__).resolve().parent
raw=torch.load(D/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt',weights_only=True,map_location='cpu')['data']
plans={q['i']:q for q in json.load(gzip.open(D/'trip_supply_20261213/schedule.json.gz'),object_hook=lambda z:{int(k) if k.isnumeric() else k:v for k,v in z.items()})}
records=[]
legs=[]
for i in sorted(plans):
 s=plans[i]
 z=raw[i];dist=z['road_distance_matrix_km'].numpy().astype(float);tw=z['time_windows'].numpy().astype(float)*60-600
 for j in range(30):
  xs=json.load(gzip.open(S/'raw'/f'{i:03}_{j:02}.json.gz'));result={}
  for x in xs:
   k=x['label'];ev=x['log']
   p={q['order'] for q in ev if q['event']=='accept' and q['initial']}
   f={q['order'] for q in ev if q['event']=='accept' and not q['initial']}
   starts={q['trip']:q['time'] for q in ev if q['event']=='trip_start'}
   ends={q['trip']:q['time'] for q in ev if q['event']=='return'}
   service={q['node']:q for q in ev if q['event']=='service'}
   elapsed=[end-starts[t] for t,end in ends.items()]
   kilometers=sum(dist[e['source'],e.get('target',0)] for e in ev if e['event'] in {'leg_start','return_leg_start'})
   overtime=sum(t>180.006 for t in elapsed)
   closed={v for v in p|f if service[v+50]['finish']<=360.006}
   windows={v for v in closed if service[v]['start']<=tw[v-1,1]+.006 and service[v+50]['arrival']<=tw[v+49,1]+.006}
   late={v for v in p if service[v]['start']-s['tar'][v]>5.006}
   longride={v for v in p if service[v+50]['start']-service[v]['finish']>s['bound'][v]+.006}
   ok=(p&windows)-late-longride
   cargo=len(f&closed);both=len(f&windows)
   link=[t for t,pre in enumerate(x['prev']) if pre>=0]
   delay=[starts[t]-s['dep'][x['ids'][t]] for t in link]
   records.append(dict(scene=i,rep=j,label=k,pax=len(p),paxok=len(ok),cargo=cargo,both=both,own5=len(late),ride=len(longride),trip=len(starts),base_n=len(s['tar']),duration=sum(elapsed),km=kilometers,overtime=overtime,late_return=sum(v>360.006 for v in ends.values()),connections=len(link),depart_late=sum(v>.006 for v in delay),depart_5=sum(v>5.006 for v in delay)))
   result[k]=(p,ok)
  for ab in ('AC','BD','BA','DC','BC'):
   pa,oa=result[ab[0]];pb,ob=result[ab[1]]
   legs.append(dict(scene=i,rep=j,arm=ab,added=len(oa-pb),gained=len((oa&pb)-ob),lost=len(ob-oa),net=len(oa)-len(ob)))
df=pd.DataFrame(records).set_index(['scene','rep','label']).sort_index()
z=pd.read_csv(A/'audit.csv.gz').set_index(['scene','rep','label']).sort_index()
assert z.index.equals(df.index)
for c in df:np.testing.assert_allclose(df[c],z[c],atol=1.e-7,rtol=0.)
print('直接由原始事件与正式路网张量重建，逐次吻合',len(df))
print(df.groupby('label').sum().T.to_string())
print(pd.DataFrame(legs).groupby('arm').sum().iloc[:,2:].to_string())
df['net']=df.km+13.4*df.overtime-8*df.cargo
df['dual']=df.km+13.4*df.overtime-8*df.both
df['timed']=df.net+df.duration/6
a,b,c,d=[df.xs(l,level='label') for l in 'ABCD']
ab,cd,ac,bd,bc=a-b,c-d,a-c,b-d,b-c
X=pd.DataFrame({'基数':a.base_n,'纯客多达标':ac.paxok,'双方承货多达标':bd.paxok,'单边承货多达标':bc.paxok,'纯客增支':ac.net,'双方增支':bd.net,'单边增支':bc.net,'增支补偿':ab.net-cd.net,'双窗补偿':ab.dual-cd.dual,'计时补偿':ab.timed-cd.timed,'维持货运':ab.net,'减班货运':cd.net,'多达标变化':bd.paxok-ac.paxok,'双窗减少':d.both-b.both})
def metrics(Y):
 q=pd.DataFrame(Y,columns=X.columns)
 for a1,b1 in [('纯客','纯客'),('双方','双方承货'),('单边','单边承货')]:
  q[a1+'单位']=q[a1+'增支']/q[b1+'多达标']
  q[a1+'覆盖百分点']=100*q[b1+'多达标']/q['基数']
 q['单位变化']=q['双方单位']-q['纯客单位']
 q['净覆盖变化百分点']=100*q['多达标变化']/q['基数']
 return q
rng=np.random.default_rng(261212);idx=rng.integers(32,size=(10000,32,1));M=X.values.reshape(32,30,-1)
W=np.vstack([M[idx[i:i+100],rng.integers(30,size=(100,32,30))].mean((1,2)) for i in range(0,10000,100)])
vals=metrics(W);q=pd.concat([metrics(X.mean().to_frame().T.values).iloc[0],vals.quantile(.025),vals.quantile(.975)],axis=1)
print(q.round(6).to_string())
sc=X.groupby(level=0).mean()['增支补偿'];print('补偿场景',sum(sc>1e-6),sum(abs(sc)<1e-6),sum(sc< -1e-6));print(sc[abs(sc)>1e-6].to_string())
