from pathlib import Path
import numpy as np, pandas as pd, zipfile, gzip, json, io,sys
D=Path(__file__).resolve().parents[2]/"deliverables/学位论文_20261209"
Z=zipfile.ZipFile(next(D.glob('六组动态调度*zip')))
out=Path(__file__).resolve().parent
def raw(name):
 return Z.read('experiments/dynamic_calibrated_20261212/'+name)
def frame(k):
 return pd.read_csv(io.BytesIO(raw(k)))
df=frame('runs.csv')
df['key']=df.arm+np.where(df.reserve==10,'R','')+np.where(df.cv==0,'D','')
assert len(df)==9792
groups={k:g.sort_values(['scene','rep']).reset_index(drop=True) for k,g in df.groupby('key')}
ref=frame('summary.csv').set_index('key')
assert set(groups)==set(ref.index)
rng=np.random.default_rng(261212);i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
W=np.vstack([np.bincount(u,minlength=960) for u in (i*30+j).reshape(10000,960)]).astype('d')
del i,j
X={}; results=[]
for k,t in groups.items():
 a=groups[k[0]+'1'+('D' if k.endswith('D') else '')]
 assert t[['scene','rep','pax','trip','demand']].equals(a[['scene','rep','pax','trip','demand']])
 assert (t.pax.sum(),t.trip.sum(),t.demand.sum())==tuple(x*(1 if len(t)==32 else 30) for x in [958,171,629])
 t['dkm']=t.km-a.km;t['dduration']=t.duration-a.duration;t['dov']=t.overtime-a.overtime
 t['full']=t.cargo*8-t.dkm-13.4*t.dov;t['timely']=t.both*8-t.dkm-13.4*t.dov;t['net']=t.cargo*8-t.km-13.4*t.overtime
 t['cashloss']=(t.full< -1e-6).astype(float);t['paidloss']=(t.timely< -1e-6).astype(float)
 w=(W.reshape(10000,32,30).sum(2)/30 if len(t)==32 else W)
 cols='accepted cargo both km dkm duration dduration full timely net cashloss paidloss moves passmoves trip pax overtime pickup ride either own5 early paxok late_return'.split()
 agg=pd.DataFrame(np.vstack([t[cols].sum().to_numpy(),w@t[cols].values]),columns=cols)/len(t)
 for n,num in zip('tripPct pickupPct ridePct eitherPct latePct earlyPct paxokPct closePct'.split(),'overtime pickup ride either own5 early paxok late_return'.split()):
  agg[n]=100*agg[num]/agg['trip' if num in ('overtime','late_return') else 'pax']
 X[k]=agg
 fields=agg.columns.intersection(ref.columns)
 assert np.allclose(agg.loc[0,fields].astype(float),ref.loc[k,fields].astype(float),atol=1e-8,rtol=0)
 assert t.both.sum()==ref.loc[k,'totalOK'] and t.cargo.sum()==ref.loc[k,'totalCargo']
 results.append([k,len(t),t.cargo.sum(),t.both.sum(),*agg.loc[0,['tripPct','latePct','eitherPct','paxokPct','full','timely']],t.dov.mean(), t.caps.mean(), t.moves.sum(),t.passmoves.sum()])
r=pd.DataFrame(results,columns='key n cargo both trip late either paxok full timely dOvertime caps moves pmoves'.split())
r.to_csv(out/'original_levels.csv',index=False);print(r.round(4).to_string(index=False),flush=True)
ct=frame('contrasts.csv')
for k,rows in ct.groupby('pair'):
 z=(X['B3']-X['B2'])-(X['A3']-X['A2']) if k=='interaction' else X[k] if '-' not in k else X[k.split('-')[0]]-X[k.split('-')[1]]
 sel=z[list(rows.metric)].values
 assert np.allclose(np.vstack((sel[0],np.percentile(sel[1:],[2.5,97.5],axis=0))).T,rows[['value','low','high']],atol=1e-8,rtol=0), k
print('verified',len(ct),'contrasts',flush=True)
st=pd.read_csv(io.BytesIO(gzip.decompress(raw('stream_runs.csv.gz'))));assert len(st)==28800
assert st.groupby(['scene','rep','stream']).arm.nunique().eq(6).all()
v=st.set_index(['stream','scene','rep','arm']).sort_index()
for arm in ['A2','A3','B2','B3']:
 t=v.xs(arm,level='arm');a=v.xs(arm[0]+'1',level='arm')
 assert np.allclose(t.full,8*t.cargo-(t.km-a.km)-13.4*(t.overtime-a.overtime))
 assert np.allclose(t.timely,t.full-8*(t.cargo-t.both))
 print(arm,'release range',t.groupby('stream').full.mean().agg(['min','max']).to_list())
# Within-plan matched passenger comparisons of actual pickup versus initial promise
obs=[]; daily=[]
for n in sorted(Z.namelist()):
 if not ('/raw/' in n and '_20_' in n and n.endswith('.json.gz')):continue
 for a in json.loads(gzip.decompress(Z.read(n))):
  key=a['arm']+('R' if a['reserve'] else '')
  pax={e['order'] for e in a['log'] if e['event']=='accept' and e.get('initial')}
  actual={e['node']:e['start'] for e in a['log'] if e['event']=='service' and e['node'] in pax}
  assert set(actual)==pax
  for o,x in actual.items():obs.append((a['i'],a['rep'],o,key,a['promises'][str(o)]['pickup_start'],x))
t=pd.DataFrame(obs,columns=['scene','rep','order','key','prom','start']);t['late']=t.start-t.prom>5.006
for k,g in t.groupby('key'):
 assert len(g)==28740 and np.array_equal(g.groupby(['scene','rep']).late.sum().values,groups[k].own5.values)
s=t.pivot(index=['scene','rep','order'],columns='key',values=['prom','start']);assert s.notna().all().all() and s.shape[0]==28740
for k in ['A2','A3','B2','B3','A2R','A3R','B2R','B3R']:
 a=k[0]+'1'
 assert np.allclose(s['prom'][k],s['prom'][a])
 l0=s['start'][a]-s['prom'][a]>5.006;l=s['start'][k]-s['prom'][k]>5.006
 bad=~l0 & l;good=l0 & ~l
 counts=bad.groupby(level=['scene','order']).sum()
 assert len(counts)==958
 daily.append([k,int(l0.sum()),int(l.sum()),int(bad.sum()),int(good.sum()),int((counts>0).sum()),int((counts>=15).sum()),int(counts.max()),int(((s['start'][k]-s['prom'][k]>10.006)&bad).sum())])
r=pd.DataFrame(daily,columns='arm base_late late new_late recovered any_new_30 at_least15 max_count new_above10'.split())
print(r.to_string(index=False));r.to_csv(out/'passengers.csv',index=False)
for k in ['B2-B1','B3-B1','B2R-B1','B3R-B1','B2R-B2','B3R-B3','B3-B2','B2-A2','B1-A1']:
 a,u=k.split('-');m=X[a]-X[u]
 for col in 'paxokPct latePct full timely tripPct both'.split():
  print(k,col, np.round([m[col][0],*np.percentile(m[col][1:],[2.5,97.5])],8))
# Per-run joint event, no inference treating repeated requests as independent.
joint=[];rec=[]
for k in ('A2','A3','B2','B3','A2R','A3R','B2R','B3R'):
 a=k[0]+'1';z=groups[k].set_index(['scene','rep']).copy()
 bad=((s['start'][a]-s['prom'][a]<=5.006)&(s['start'][k]-s['prom'][k]>5.006))
 z['newlate']=bad.groupby(level=['scene','rep']).sum()
 assert not z.newlate.isna().any()
 assert z.newlate.sum()==r.set_index('arm').loc[k,'new_late']
 assert len(z)==960
 y=z.newlate>0
 row=[k,int((z.cargo>0).sum()),int(y.sum()),int((y&(z.dov<=0)).sum())]
 for fee in ['full','timely']:
  plus=z[fee]>1.e-6
  assert (z[plus].cargo>0).all()
  row.extend([int(plus.sum()),int((plus&y).sum()),int((plus&~y).sum())])
 joint.append(row)
 rec.append(z[['key','cargo','both','dov','full','timely','newlate']])
a=pd.DataFrame(joint,columns='arm delivered affected no_more_ov_but_affected pos pos_bad pos_no_bad posT posT_bad posT_no_bad'.split())
print(a.to_string(index=False));a.to_csv(out/'joint6.csv',index=False)
pd.concat(rec).to_csv(out/'events6.csv')
