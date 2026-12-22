"""Scene-clustered paired bootstrap with nested traffic draws. Fixed demand streams."""
from pathlib import Path
import numpy as np,pandas as pd
root=Path(__file__).resolve().parent
t=pd.read_csv(root/'runs.csv')
t['plan']=t.arm.str[0]
baseline=t[t.arm.isin(['A1','B1'])].set_index(['scene','rep','cv','plan'])
t=t.join(baseline[['km','duration','overtime']],on=baseline.index.names,rsuffix='_ref',validate='many_to_one')
for k in ('km','duration','overtime'):t['d'+k]=t[k]-t[k+'_ref']
t['full']=8*t.cargo-t.dkm-13.4*t.dovertime
t['timely']=8*t.both-t.dkm-13.4*t.dovertime
t['net']=8*t.cargo-t.km-13.4*t.overtime
t['cashloss']=(t.full<-1e-6).astype(float)
t['paidloss']=(t.timely<-1e-6).astype(float)
t.to_csv(root/'balances.csv',index=False)
rng=np.random.default_rng(261212)
# Compress the nested paired draws to counts; all arms use identical weights.
i=rng.integers(32,size=(10000,32,1))
j=rng.integers(30,size=(10000,32,30))
W=np.empty((10001,960));W[0]=1
for idx,ids in enumerate((i*30+j).reshape(10000,960),start=1):W[idx]=np.bincount(ids,minlength=960)
del i,j
ratios={'tripPct':('overtime','trip'),'pickupPct':('pickup','pax'),'ridePct':('ride','pax'),'eitherPct':('either','pax'),'latePct':('own5','pax'),'earlyPct':('early','pax'),'paxokPct':('paxok','pax'),'closePct':('late_return','trip')}
metrics='accepted cargo both km dkm duration dduration full timely net cashloss paidloss moves passmoves'.split()
cols=metrics+list(ratios)
out={};summary=[]
rides=pd.read_csv(root/'ride.csv').set_index(['cv','reserve','arm'])
for (cv,r,a),g in t.groupby(['cv','reserve','arm']):
    g=g.sort_values(['scene','rep'])
    assert g[['scene','rep']].values.tolist()==[[i,j] for i in sorted(t.scene.unique()) for j in range(30 if cv else 1)]
    assert g.pax.sum()==958*(30 if cv else 1) and g.demand.sum()==629*(30 if cv else 1) and g.trip.sum()==171*(30 if cv else 1)
    w=W if cv else W.reshape(10001,32,30).sum(2)/30
    den=g.select_dtypes('number')
    m=pd.DataFrame(redacted@example.org,columns=den.columns)
    mm=m[metrics].copy()/len(g)
    for name,(num,den) in ratios.items():mm[name]=m[num]/m[den]*100
    z=a+('R' if r else '')+('D' if not cv else '')
    out[z]=mm.to_numpy()
    summary.append(dict(key=z,**mm.iloc[0].to_dict(),**rides.loc[cv,r,a].to_dict(),totalCargo=g.cargo.sum(),totalOK=g.both.sum()))
summary=pd.DataFrame(summary)
summary.to_csv(root/'summary.csv',index=False)
print(summary[['key','cargo','both','km','dkm','dduration','full','timely','tripPct','eitherPct','ridePct','latePct','earlyPct','paxokPct','p95','totalCargo','totalOK']].round(5).to_string(index=False))
rows=[]
def add(h,values):
    lo,hi=np.percentile(values[1:],[2.5,97.5],axis=0)
    for k,v,l,u in zip(cols,values[0],lo,hi):rows.append(dict(pair=h,metric=k,value=v,low=l,high=u))
for k,v in out.items():add(k,v)
for a,b in [('B1','A1'),('B2','A2'),('B3','A3'),('A2','A1'),('A3','A1'),('B2','B1'),('B3','B1'),('A3','A2'),('B3','B2'),('B3R','B2R'),('A3R','A2R'),('B2R','A2R'),('B3R','A3R')]+[(x+'R',x) for x in ['A2','A3','B2','B3']]:
    add(a+'-'+b,out[a]-out[b])
add('interaction',(out['B3']-out['B2'])-(out['A3']-out['A2']))
c=pd.DataFrame(rows)
c.to_csv(root/'contrasts.csv',index=False)
for pair,df in c.groupby('pair',sort=False):
    if 'D' in pair:continue
    print(pair,' '.join(f'{x.metric} {x.value:.3f}[{x.low:.3f},{x.high:.3f}]' for x in df.itertuples() if x.metric in ['cargo','both','tripPct','eitherPct','full','timely','net']))
